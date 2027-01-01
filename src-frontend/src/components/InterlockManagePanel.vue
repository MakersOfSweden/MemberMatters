<template>
  <div class="full-width" style="max-width: 800px">
    <p class="text-body1">{{ $t('access.trainerPanelDesc') }}</p>

    <p v-if="loaded && !managedInterlocks.length" class="text-grey-7">
      {{ $t('access.noManagedInterlocks') }}
    </p>

    <q-expansion-item
      v-for="interlock in managedInterlocks"
      :key="interlock.id"
      bordered
      class="q-mb-md rounded-borders"
    >
      <template v-slot:header>
        <q-item-section>
          <q-item-label>{{ interlock.name }}</q-item-label>
          <q-item-label v-if="interlock.description" caption>
            <linkified-text :text="interlock.description" />
          </q-item-label>
        </q-item-section>
        <q-item-section side>
          <q-badge color="blue">{{ $t('access.roleTrainer') }}</q-badge>
        </q-item-section>
      </template>

      <q-card>
        <q-card-section>
          <div class="row items-center q-mb-sm">
            <div class="text-subtitle2 col">
              {{ $t('access.authorisedMembers') }}
            </div>
            <q-btn
              flat
              dense
              color="positive"
              :icon="icons.addAlternative"
              :label="$t('access.grantAccess')"
              @click="openGrant(interlock)"
            />
          </div>
          <q-list bordered separator>
            <q-item
              v-if="!interlock.users.length && !interlock.trainers.length"
            >
              <q-item-section class="text-grey-6 text-caption">
                {{ $t('access.noMembersWithAccess') }}
              </q-item-section>
            </q-item>
            <q-item v-for="u in interlock.users" :key="'user-' + u.userId">
              <q-item-section avatar>
                <q-icon :name="icons.profile" color="positive" />
              </q-item-section>
              <q-item-section>
                <q-item-label>{{ u.name }}</q-item-label>
                <q-item-label caption>{{ grantText(u) }}</q-item-label>
              </q-item-section>
              <q-item-section side>
                <!-- Only another admin can revoke an admin's access. -->
                <q-badge v-if="u.isAdmin" color="grey-7">{{
                  $t('access.roleAdmin')
                }}</q-badge>
                <q-btn
                  v-else
                  flat
                  dense
                  round
                  :icon="icons.revokeAccess"
                  color="negative"
                  @click="revokeAccess(interlock, u)"
                >
                  <q-tooltip>{{ $t('access.revokeAccess') }}</q-tooltip>
                </q-btn>
              </q-item-section>
            </q-item>
            <!-- Trainers can use the interlock too. They are listed without a
                 revoke button because only an admin can remove a trainer. -->
            <q-item
              v-for="t in interlock.trainers"
              :key="'trainer-' + t.userId"
            >
              <q-item-section avatar>
                <q-icon :name="icons.profile" color="positive" />
              </q-item-section>
              <q-item-section>
                <q-item-label>{{ t.name }}</q-item-label>
                <q-item-label caption>{{ grantText(t) }}</q-item-label>
              </q-item-section>
              <q-item-section side>
                <q-badge color="blue">{{ $t('access.roleTrainer') }}</q-badge>
              </q-item-section>
            </q-item>
          </q-list>
        </q-card-section>
      </q-card>
    </q-expansion-item>

    <q-dialog v-model="grantDialog" @show="$refs.memberSelect?.focus()">
      <q-card style="min-width: 350px">
        <q-card-section class="row items-center">
          <div class="text-h6">{{ $t('access.grantAccess') }}</div>
          <q-space />
          <q-btn :icon="icons.close" flat round dense v-close-popup />
        </q-card-section>

        <q-card-section>
          <q-select
            ref="memberSelect"
            v-model="selectedMembers"
            use-input
            use-chips
            multiple
            clearable
            outlined
            :label="$t('access.searchMembers')"
            :options="memberOptions"
            option-label="name"
            option-value="id"
            @filter="searchMembers"
            @keydown.enter="onMemberSearchEnter"
            @add="clearMemberSearch"
          >
            <template v-slot:option="scope">
              <q-item v-bind="scope.itemProps">
                <q-item-section>
                  <q-item-label>{{ scope.opt.name }}</q-item-label>
                  <q-item-label caption>{{ scope.opt.email }}</q-item-label>
                </q-item-section>
              </q-item>
            </template>
            <template v-slot:no-option>
              <q-item>
                <q-item-section class="text-grey">
                  {{ $t('access.typeToSearchMembers') }}
                </q-item-section>
              </q-item>
            </template>
          </q-select>
        </q-card-section>

        <q-card-actions align="right">
          <q-btn flat :label="$t('button.cancel')" v-close-popup />
          <q-btn
            :label="$t('access.grantAccess')"
            color="primary"
            :disable="!chosenMembers.length"
            :loading="granting"
            @click="confirmGrant"
          />
        </q-card-actions>
      </q-card>
    </q-dialog>
  </div>
</template>

<script>
import icons from '@icons';
import LinkifiedText from '@components/LinkifiedText.vue';
import { formatDate } from '@mixins/formatMixin';
import { enterAction, grantCaption } from '../utils/interlockAccess';
import { inSequence } from '../utils/inSequence';

export default {
  name: 'InterlockManagePanel',
  components: { LinkifiedText },

  data() {
    return {
      loaded: false,
      managedInterlocks: [],
      grantDialog: false,
      grantInterlock: null,
      selectedMembers: [],
      memberOptions: [],
      // A grant is in flight: Enter or a second click mustn't send it again.
      granting: false,
    };
  },

  computed: {
    icons() {
      return icons;
    },
    // The select's clear button sets its value to null, not [].
    chosenMembers() {
      return this.selectedMembers ?? [];
    },
  },

  mounted() {
    this.loadManagedInterlocks();
  },

  methods: {
    grantText(member) {
      const { key, params } = grantCaption(member, (date) =>
        formatDate(date, false)
      );
      return this.$t(key, params);
    },

    requestFailed() {
      this.$q.dialog({
        title: this.$t('error.error'),
        message: this.$t('error.requestFailed'),
      });
    },

    loadManagedInterlocks() {
      return this.$axios
        .get('/api/access/interlocks/managed/')
        .then((response) => {
          this.managedInterlocks = response.data;
          this.loaded = true;
        })
        .catch(() => this.requestFailed());
    },

    openGrant(interlock) {
      this.grantInterlock = interlock;
      this.selectedMembers = [];
      this.memberOptions = [];
      this.grantDialog = true;
    },

    onMemberSearchEnter(event) {
      const action = enterAction(
        this.$refs.memberSelect?.getOptionIndex() ?? -1,
        this.chosenMembers.length > 0
      );
      if (action !== 'submit') return;
      event.preventDefault();
      this.confirmGrant();
    },
    clearMemberSearch() {
      // A multiple select keeps the picked option highlighted, so the next
      // Enter would unpick it rather than submit. Clearing the search resets
      // the highlight.
      this.$refs.memberSelect?.updateInputValue('');
    },

    searchMembers(val, update) {
      if (val.trim().length < 2) {
        update(() => {
          this.memberOptions = [];
        });
        return;
      }
      this.$axios
        .get('/api/access/members/search/', {
          params: { q: val, exclude_interlock: this.grantInterlock.id },
        })
        .then((response) => {
          update(
            () => {
              this.memberOptions = response.data;
            },
            (select) => {
              // Highlight the top match so Enter picks it. This runs after
              // QSelect has redrawn its menu, which a nextTick would not.
              if (select.options.length && select.getOptionIndex() === -1)
                select.moveOptionSelection(1, true);
            }
          );
        })
        .catch(() => {
          update(() => {
            this.memberOptions = [];
          });
        });
    },

    confirmGrant() {
      if (this.granting) return;
      this.granting = true;
      const interlock = this.grantInterlock;
      inSequence(this.chosenMembers, (member) =>
        this.$axios.put(
          `/api/access/interlocks/${interlock.id}/authorise/${member.id}/`
        )
      ).then((failed) => {
        this.granting = false;
        this.grantDialog = false;
        this.loadManagedInterlocks();
        if (failed) this.requestFailed();
      });
    },

    revokeAccess(interlock, member) {
      const keys = 'confirmRevokeAccess';
      this.$q
        .dialog({
          title: this.$t(`access.${keys}Title`),
          message: this.$t(`access.${keys}Message`, {
            name: member.name,
            interlock: interlock.name,
          }),
          persistent: true,
          ok: { label: this.$t('button.ok'), color: 'negative' },
          cancel: { label: this.$t('button.cancel'), flat: true },
        })
        .onOk(() => {
          this.$axios
            .put(
              `/api/access/interlocks/${interlock.id}/revoke/${member.userId}/`
            )
            .then(() => this.loadManagedInterlocks())
            .catch(() => this.requestFailed());
        });
    },
  },
};
</script>
