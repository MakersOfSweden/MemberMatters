<template>
  <q-dialog
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <q-card style="width: 560px; max-width: 95vw">
      <q-card-section>
        <div class="text-h6">Export CSV</div>
        <div class="text-grey-7">{{ countText }}</div>
        <q-checkbox
          v-model="excludeOptedOut"
          :label="`Leave out members who opted out of email exports (${optedOut})`"
          dense
          class="q-mt-sm"
        />
      </q-card-section>

      <q-card-section class="q-pt-none">
        <div class="text-subtitle2 q-mb-xs">Include</div>
        <div class="row">
          <div
            v-for="(half, index) in halves"
            :key="index"
            class="col-12 col-sm-6 column"
          >
            <q-checkbox
              v-for="field in half"
              :key="field.key"
              v-model="picked"
              :val="field.key"
              :label="field.label"
              dense
              class="q-py-xs"
            />
          </div>
        </div>
      </q-card-section>

      <q-card-section class="q-pt-none">
        <div class="text-caption text-grey-7 q-mb-xs">
          For Excel, LibreOffice or Google Sheets, pick escaped fields: cells
          can't run as formulas, and Excel shows å, ä and ö correctly.
        </div>
        <q-option-group v-model="escaped" :options="formatOptions" dense />
      </q-card-section>

      <q-card-actions align="right">
        <q-btn v-close-popup flat label="Cancel" />
        <q-btn
          color="primary"
          label="Export"
          :disable="!picked.length"
          @click="submit"
        />
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script lang="ts">
import { defineComponent, PropType } from 'vue';
import { ExportChoices } from '../../utils/memberExport';

interface FieldChoice {
  key: string;
  label: string;
}

// Asks which members and which information go into the CSV, and whether it
// is for a spreadsheet, before it is downloaded.
export default defineComponent({
  name: 'MemberExportDialog',
  props: {
    modelValue: {
      type: Boolean,
      default: false,
    },
    fields: {
      type: Array as PropType<FieldChoice[]>,
      required: true,
    },
    // What the dialog shows ticked when it opens.
    choices: {
      type: Object as PropType<ExportChoices>,
      required: true,
    },
    count: {
      type: Number,
      required: true,
    },
    // How many of the counted members opted out of email exports.
    optedOut: {
      type: Number,
      required: true,
    },
  },
  emits: ['update:modelValue', 'export'],
  data() {
    return {
      picked: [...this.choices.fields],
      excludeOptedOut: this.choices.excludeOptedOut,
      escaped: this.choices.escaped,
      formatOptions: [
        { label: 'Pure CSV', value: false },
        { label: 'CSV with escaped fields', value: true },
      ],
    };
  },
  computed: {
    countText(): string {
      return this.count === 1
        ? '1 member matches your search and filters.'
        : `${this.count} members match your search and filters.`;
    },
    halves(): FieldChoice[][] {
      const middle = Math.ceil(this.fields.length / 2);
      return [this.fields.slice(0, middle), this.fields.slice(middle)];
    },
  },
  watch: {
    modelValue(open: boolean) {
      if (!open) return;
      this.picked = [...this.choices.fields];
      this.excludeOptedOut = this.choices.excludeOptedOut;
      this.escaped = this.choices.escaped;
    },
  },
  methods: {
    submit() {
      const choices: ExportChoices = {
        fields: [...this.picked],
        excludeOptedOut: this.excludeOptedOut,
        escaped: this.escaped,
      };
      this.$emit('export', choices);
      this.$emit('update:modelValue', false);
    },
  },
});
</script>
