<template>
  <div class="row items-start">
    <q-btn-dropdown
      v-if="$q.screen.lt.md"
      class="q-mb-sm"
      color="primary"
      :icon="icons.export"
      :label="$t('adminTools.exportOptions')"
    >
      <q-list>
        <q-item v-close-popup clickable @click="openExportDialog">
          <q-item-section>
            <q-item-label>{{ $t('adminTools.exportCsv') }}</q-item-label>
          </q-item-section>
        </q-item>

        <q-item v-close-popup clickable @click="copyEmailsToClipboard">
          <q-item-section>
            <q-item-label>{{ $t('adminTools.emailAddresses') }}</q-item-label>
          </q-item-section>
        </q-item>
      </q-list>
    </q-btn-dropdown>

    <template v-else>
      <q-btn
        class="q-mr-sm q-mb-sm"
        color="primary"
        :icon="icons.export"
        :label="$t('adminTools.exportCsv')"
        @click="openExportDialog"
      />
      <q-btn
        class="q-mb-sm"
        color="primary"
        :icon="icons.email"
        :label="$t('adminTools.emailAddresses')"
        @click="copyEmailsToClipboard"
      />
    </template>

    <member-export-dialog
      v-model="dialogOpen"
      :fields="exportFields"
      :picks="picks"
      :count="members.length"
      @export="downloadCsv"
    />
  </div>
</template>

<script lang="ts">
import { defineComponent, PropType } from 'vue';
import { copyToClipboard, exportFile } from 'quasar';
import icons from '@icons';
import MemberExportDialog from '@components/AdminTools/MemberExportDialog.vue';
import { MemberProfile } from 'types/member';
import {
  emailExportMembers,
  ExportField,
  initialPicks,
  memberEmailList,
  pickedColumns,
  toCsv,
} from '../../utils/memberExport';

// The export dialog's choices, kept per tab on this device so the next export
// starts from them. Storage can be missing or throw (private windows, blocked
// site data); the dialog then starts from its defaults.
function loadExportPrefs(key: string): { fields?: unknown } {
  try {
    return JSON.parse(window.localStorage.getItem(key) ?? '{}') ?? {};
  } catch {
    return {};
  }
}

function saveExportPrefs(key: string, prefs: { fields: string[] }) {
  try {
    window.localStorage.setItem(key, JSON.stringify(prefs));
  } catch {
    // Not remembered; the export itself still goes ahead.
  }
}

// Export CSV / Copy Email List for whatever rows the parent list is showing.
export default defineComponent({
  name: 'MemberExportButtons',
  components: { MemberExportDialog },
  props: {
    members: {
      type: Array as PropType<MemberProfile[]>,
      required: true,
    },
    exportFields: {
      type: Array as PropType<ExportField<MemberProfile>[]>,
      required: true,
    },
    // Which tab's export choices to remember.
    exportKey: {
      type: String,
      required: true,
    },
    filename: {
      type: String,
      default: 'member-export.csv',
    },
  },
  data() {
    return {
      dialogOpen: false,
      picks: [] as string[],
    };
  },
  computed: {
    icons() {
      return icons;
    },
    prefsKey(): string {
      return `mm.adminExport.${this.exportKey}`;
    },
  },
  methods: {
    openExportDialog() {
      this.picks = initialPicks(
        this.exportFields,
        loadExportPrefs(this.prefsKey).fields
      );
      this.dialogOpen = true;
    },
    downloadCsv(picked: string[]) {
      saveExportPrefs(this.prefsKey, { fields: picked });
      const status = exportFile(
        this.filename,
        toCsv(this.members, pickedColumns(this.exportFields, picked)),
        'text/csv'
      );

      if (status !== true) {
        this.$q.notify({
          message: this.$t('error.downloadFailed'),
          color: 'negative',
          icon: 'warning',
        });
      }
    },
    copyEmailsToClipboard() {
      copyToClipboard(memberEmailList(this.members))
        .then(() => {
          this.$q.dialog({
            dark: true,
            title: this.$t(
              'adminTools.copyEmailListSuccess',
              this.members.length
            ),
            message: this.$t(
              'adminTools.copyEmailListSuccessDescription',
              this.members.length - emailExportMembers(this.members).length
            ),
          });
        })
        .catch(() => {
          this.$q.dialog({
            dark: true,
            title: this.$t('error.copyToClipboard'),
            message: this.$t('error.copyToClipboardDescription'),
          });
        });
    },
  },
});
</script>
