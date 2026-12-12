<template>
  <q-dialog ref="dialog" @hide="onDialogHide">
    <!-- <q-card class="q-dialog-plugin"> -->
    <q-card
      class="q-dialog-plugin column"
      style="max-width: 800px; width: 100%; height: 650px"
    >
      <!-- <h3>
      {{ device.name }}
    </h3> -->
      <q-tabs
        v-model="tab"
        align="justify"
        narrow-indicator
        class="bg-primary text-white"
      >
        <q-tab name="manageDevice" :label="$t('menuLink.manageDevice')" />
        <q-tab name="stats" :label="$t('adminTools.stats')" />
        <q-tab
          v-if="deviceType === 'interlocks'"
          name="roles"
          :label="$t('access.rolesTab')"
        />
      </q-tabs>
      <q-separator />
      <q-tab-panels v-model="tab" animated class="col" style="overflow-y: auto">
        <q-tab-panel name="manageDevice" class="q-px-lg q-py-lg">
          <q-card-section>
            <q-form ref="formRef">
              <div class="column q-gutter-md q-px-sm">
                <q-input
                  v-model="device.name"
                  outlined
                  :label="$t(`${deviceType}.name`)"
                  :debounce="debounceLength"
                  @update:model-value="saveChange('name')"
                >
                  <template v-slot:append>
                    <saved-notification
                      :success="saved.name"
                      show-text
                      :error="saved.error"
                    />
                  </template>
                </q-input>

                <q-input
                  v-model="device.description"
                  outlined
                  :label="$t(`${deviceType}.description`)"
                  :debounce="debounceLength"
                  @update:model-value="saveChange('description')"
                >
                  <template v-slot:append>
                    <saved-notification
                      :success="saved.description"
                      show-text
                      :error="saved.error"
                    />
                  </template>
                </q-input>

                <q-input
                  v-model="device.ipAddress"
                  outlined
                  :label="$t('form.ipAddress')"
                  disable
                >
                  <template v-slot:append>
                    <saved-notification
                      :success="saved.ipAddress"
                      show-text
                      :error="saved.error"
                    />
                  </template>
                </q-input>

                <q-input
                  v-if="deviceType === 'interlocks'"
                  v-model="device.serialNumber"
                  outlined
                  maxlength="50"
                  :label="$t('interlocks.serialNumber')"
                  :hint="$t('interlocks.serialNumberEditHint')"
                  :debounce="debounceLength"
                  @update:model-value="saveChange('serialNumber')"
                >
                  <template v-slot:append>
                    <saved-notification
                      :success="saved.serialNumber"
                      show-text
                      :error="saved.error"
                    />
                  </template>
                </q-input>

                <div class="column">
                  <div class="row items-center">
                    <q-checkbox
                      v-model="device.defaultAccess"
                      :label="$t('access.defaultAccess')"
                      :debounce="debounceLength"
                      @update:model-value="saveChange('defaultAccess')"
                    />
                    <q-space />
                    <saved-notification
                      :success="saved.defaultAccess"
                      show-text
                      :error="saved.error"
                    />
                  </div>

                  <div class="row items-center">
                    <q-checkbox
                      v-model="device.maintenanceLockout"
                      :label="$t('access.maintenanceLockout')"
                      :debounce="debounceLength"
                      @update:model-value="saveChange('maintenanceLockout')"
                    />
                    <q-space />
                    <saved-notification
                      :success="saved.maintenanceLockout"
                      show-text
                      :error="saved.error"
                    />
                  </div>
                  <div class="row items-center">
                    <q-checkbox
                      v-model="device.playThemeOnSwipe"
                      :label="$t('access.playTheme')"
                      :debounce="debounceLength"
                      @update:model-value="saveChange('playTheme')"
                    />
                    <q-space />
                    <saved-notification
                      :success="saved.playTheme"
                      show-text
                      :error="saved.error"
                    />
                  </div>
                  <div class="row items-center">
                    <q-checkbox
                      v-model="device.exemptFromSignin"
                      :label="$t('access.exemptSignin')"
                      :debounce="debounceLength"
                      @update:model-value="saveChange('exemptSignin')"
                    />
                    <q-space />
                    <saved-notification
                      :success="saved.exemptSignin"
                      show-text
                      :error="saved.error"
                    />
                  </div>
                  <div class="row items-center q-gutter-sm">
                    <q-checkbox
                      v-model="device.hiddenToMembers"
                      :label="$t('access.hiddenToMembers')"
                      :debounce="debounceLength"
                      @update:model-value="saveChange('hiddenToMembers')"
                    />
                    <q-space />
                    <saved-notification
                      :success="saved.hiddenToMembers"
                      show-text
                      :error="saved.error"
                    />
                  </div>
                </div>

                <div class="row">
                  <q-btn
                    :disable="
                      unlockLoading || device.offline || disabled.unlock
                    "
                    :loading="unlockLoading"
                    class="q-mr-sm"
                    size="sm"
                    color="accent"
                    @click.stop="unlockDevice()"
                  >
                    <q-icon :name="icons.unlock" />
                    <q-tooltip>
                      {{ $t('device.unlock') }}
                    </q-tooltip>
                  </q-btn>

                  <q-btn
                    :disable="lockLoading || device.offline || disabled.lock"
                    :loading="lockLoading"
                    class="q-mr-sm"
                    size="sm"
                    color="accent"
                    @click.stop="lockDevice()"
                  >
                    <q-icon :name="icons.lock" />
                    <q-tooltip>
                      {{ $t('device.lock') }}
                    </q-tooltip>
                  </q-btn>

                  <q-btn
                    :disable="
                      rebootLoading || device.offline || disabled.reboot
                    "
                    :loading="rebootLoading"
                    class="q-mr-sm"
                    size="sm"
                    color="accent"
                    @click.stop="rebootDevice()"
                  >
                    <q-icon :name="icons.reboot" />
                    <q-tooltip>
                      {{ $t('device.reboot') }}
                    </q-tooltip>
                  </q-btn>

                  <q-btn
                    :disable="syncLoading || device.offline || disabled.sync"
                    :loading="syncLoading"
                    class="q-mr-sm"
                    size="sm"
                    color="accent"
                    @click.stop="syncDevice()"
                  >
                    <q-icon :name="icons.sync" />
                    <q-tooltip>
                      {{ $t('device.sync') }}
                    </q-tooltip>
                  </q-btn>

                  <q-btn
                    type="reset"
                    class="q-mr-sm"
                    size="sm"
                    color="negative"
                    :loading="removeLoading"
                    :disabled="removeLoading"
                    @click="removeDevice"
                  >
                    <q-icon :name="icons.delete" />
                    <q-tooltip>
                      {{ $t(`device.remove`) }}
                    </q-tooltip>
                  </q-btn>

                  <q-space />
                </div>
              </div>
            </q-form>
          </q-card-section>
        </q-tab-panel>

        <q-tab-panel name="stats">
          <div class="row flex content-start justify-center">
            <q-table
              :rows="device.userStats"
              :columns="columnI18n"
              row-key="key"
              :filter="filter"
              v-model:pagination="devicePagination"
              :dense="$q.screen.lt.md"
              :grid="$q.screen.xs"
              class="table"
              :loading="loading"
              :no-data-label="$t('error.noData')"
              style="width: 90%"
            >
              <template v-slot:top-right>
                <q-input
                  ref="searchInput"
                  v-model="filter"
                  outlined
                  dense
                  debounce="300"
                  placeholder="Search"
                >
                  <template v-slot:append>
                    <q-icon :name="icons.search" />
                  </template>
                </q-input>
              </template>
            </q-table>
          </div>
        </q-tab-panel>

        <q-tab-panel v-if="deviceType === 'interlocks'" name="roles">
          <div class="q-mb-lg">
            <div class="row items-center q-mb-xs">
              <div class="text-subtitle2 col">{{ $t('access.trainers') }}</div>
              <q-btn
                flat
                dense
                size="sm"
                color="blue"
                :icon="icons.addAlternative"
                :label="$t('access.assignTrainer')"
                @click="openRoleAssign('trainer')"
              />
            </div>
            <q-list bordered separator dense>
              <q-item v-if="!membersWithRole('trainer').length">
                <q-item-section class="text-grey-6 text-caption">
                  {{ $t('access.noTrainers') }}
                </q-item-section>
              </q-item>
              <q-item v-for="m in membersWithRole('trainer')" :key="m.userId">
                <q-item-section>
                  <q-item-label>{{ m.name }}</q-item-label>
                  <q-item-label caption>{{ grantText(m) }}</q-item-label>
                </q-item-section>
                <q-item-section side>
                  <q-btn
                    flat
                    dense
                    round
                    size="sm"
                    color="negative"
                    :icon="icons.revokeAccess"
                    @click="revokeRole(m, 'trainer')"
                  >
                    <q-tooltip>{{ $t('access.revokeTrainer') }}</q-tooltip>
                  </q-btn>
                </q-item-section>
              </q-item>
            </q-list>
          </div>

          <div>
            <div class="row items-center q-mb-xs">
              <div class="text-subtitle2 col">
                {{ $t('access.authorisedMembers') }}
              </div>
              <q-btn
                flat
                dense
                size="sm"
                color="positive"
                :icon="icons.addAlternative"
                :label="$t('access.grantAccess')"
                @click="openRoleAssign('user')"
              />
            </div>
            <q-list bordered separator dense>
              <q-item v-if="!(device.authorisedMembers || []).length">
                <q-item-section class="text-grey-6 text-caption">
                  {{ $t('access.noMembersWithAccess') }}
                </q-item-section>
              </q-item>
              <q-item v-for="m in membersWithRole('user')" :key="m.userId">
                <q-item-section>
                  <q-item-label>{{ m.name }}</q-item-label>
                  <q-item-label caption>{{ grantText(m) }}</q-item-label>
                </q-item-section>
                <q-item-section side>
                  <q-btn
                    flat
                    dense
                    round
                    size="sm"
                    color="negative"
                    :icon="icons.revokeAccess"
                    @click="revokeRole(m, 'user')"
                  >
                    <q-tooltip>{{ $t('access.revokeAccess') }}</q-tooltip>
                  </q-btn>
                </q-item-section>
              </q-item>
              <!-- Trainers can use the interlock too; they're removed from
                   the trainers list above. -->
              <q-item
                v-for="m in membersWithRole('trainer')"
                :key="'trainer-' + m.userId"
              >
                <q-item-section>
                  <q-item-label>{{ m.name }}</q-item-label>
                  <q-item-label caption>{{ grantText(m) }}</q-item-label>
                </q-item-section>
                <q-item-section side>
                  <q-badge color="blue">{{ $t('access.roleTrainer') }}</q-badge>
                </q-item-section>
              </q-item>
            </q-list>
          </div>
        </q-tab-panel>
      </q-tab-panels>

      <q-dialog
        v-model="roleAssignDialog"
        @show="$refs.roleMemberSelect?.focus()"
      >
        <q-card style="min-width: 350px">
          <q-card-section class="row items-center">
            <div class="text-h6">{{ roleAssignLabel }}</div>
            <q-space />
            <q-btn :icon="icons.close" flat round dense v-close-popup />
          </q-card-section>
          <q-card-section>
            <q-select
              ref="roleMemberSelect"
              v-model="selectedRoleMembers"
              use-input
              clearable
              multiple
              use-chips
              outlined
              :label="$t('access.searchMembers')"
              :options="roleMemberOptions"
              option-label="name"
              option-value="id"
              @filter="searchRoleMembers"
              @keydown.enter="onRoleMemberSearchEnter"
              @add="clearRoleMemberSearch"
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
              color="primary"
              :label="roleAssignLabel"
              :disable="!roleMembers.length"
              :loading="assigning"
              @click="confirmRoleAssign"
            />
          </q-card-actions>
        </q-card>
      </q-dialog>

      <q-card-actions align="right" class="row">
        <div class="q-pr-sm">
          {{ device.name }}
        </div>
        <q-btn
          color="primary"
          label="Previous"
          @click="onPreviousClick"
          :disable="deviceCount < 2"
        />
        <q-btn
          color="primary"
          label="Next"
          @click="onNextClick"
          :disable="deviceCount < 2"
        />
        <q-btn color="primary" label="Close" @click="onOKClick" />
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script>
import icons from '@icons';
import { mapGetters, mapActions } from 'vuex';
import formMixin from '@mixins/formMixin';
import formatMixin from '@mixins/formatMixin';
import SavedNotification from '@components/SavedNotification.vue';
import { ref } from 'vue';
import { useCtrlF } from 'src/composables/search';
import { formatDate } from '@mixins/formatMixin';
import {
  enterAction,
  grantCaption,
  indexOfId,
  membersWithRole,
  stepIndex,
} from '../../utils/interlockAccess';
import { keepFormFields } from '../../utils/deviceForm';
import { inSequence } from '../../utils/inSequence';

export default {
  emits: ['ok', 'cancel', 'hide'],
  components: {
    SavedNotification,
  },
  mixins: [formMixin, formatMixin],
  props: {
    deviceId: {
      type: String,
      default: '',
    },
    deviceType: {
      type: String,
      default: '',
    },
    // ...your custom props
  },
  setup() {
    const searchInput = ref(null);
    useCtrlF(searchInput);
    return { searchInput };
  },
  data() {
    return {
      tab: 'manageDevice',
      interval: null,
      removeLoading: false,
      syncLoading: false,
      rebootLoading: false,
      lockLoading: false,
      unlockLoading: false,
      loading: false,
      errorLoading: false,
      updateInterval: null,
      disabled: {
        unlock: false,
        lock: false,
        reboot: false,
        sync: false,
      },
      roleAssignDialog: false,
      roleAssignRole: 'user',
      selectedRoleMembers: [],
      roleMemberOptions: [],
      // A role change is in flight: Enter or a second click mustn't resend it.
      assigning: false,
      filter: '',
      devicePagination: {
        sortBy: 'desc',
        descending: false,
        rowsPerPage: this.$q.screen.xs ? 3 : 8,
      },
      saved: {
        // if there was an error saving the form
        error: false,

        name: false,
        description: false,
        ipAddress: false,
        serialNumber: false,
        defaultAccess: false,
        maintenanceLockout: false,
        playThemeOnSwipe: false,
        exemptFromSignin: false,
        hiddenToMembers: false,
      },
      device: {
        name: '',
        description: '',
        ipAddress: '',
        defaultAccess: null,
        maintenanceLockout: null,
        playThemeOnSwipe: null,
        exemptFromSignin: null,
        hiddenToMembers: null,
        usage: null,
        stats: [],
      },
      deviceIndex: 1,
    };
  },
  mounted() {
    Promise.allSettled([
      this.getDoors(),
      this.getInterlocks(),
      this.getMemberbucksDevices(),
    ]).then(() => {
      this.initForm();
      if (!this.device.id) this.$router.push({ name: 'Error404' });
    });

    this.interval = setInterval(() => {
      Promise.allSettled([
        this.getDoors(),
        this.getInterlocks(),
        this.getMemberbucksDevices(),
      ]).then(() => {
        // Refresh the shown device in place, keeping any half-typed form
        // edits. Not while the member search is open, so a refresh can't
        // change the device under it.
        if (!this.roleAssignDialog) this.syncCurrentDevice(true);
      });
    }, 30 * 1000);

    // find the device index from the devices list
    if (this.deviceType === 'doors') {
      this.deviceIndex = this.doors.findIndex(
        (item) => String(item.id) === this.deviceId
      );
    } else if (this.deviceType === 'interlocks') {
      this.disabled.sync = true;
      this.deviceIndex = this.interlocks.findIndex(
        (item) => String(item.id) === this.deviceId
      );
    } else if (this.deviceType === 'memberbucks-devices') {
      this.disabled = {
        unlock: true,
        lock: true,
        reboot: true,
        sync: true,
      };
      this.deviceIndex = this.memberbucksDevices.findIndex(
        (item) => String(item.id) === this.deviceId
      );
    } else {
      console.error('Invalid device type: ', this.deviceType);
    }
  },
  methods: {
    ...mapActions('adminTools', [
      'getDoors',
      'getInterlocks',
      'getMemberbucksDevices',
    ]),
    ...mapGetters('config', ['siteLocaleCurrency']),
    deviceList() {
      if (this.deviceType === 'doors') return this.doors;
      if (this.deviceType === 'interlocks') return this.interlocks;
      if (this.deviceType === 'memberbucks-devices')
        return this.memberbucksDevices;
      return [];
    },
    // Opens the device the dialog was asked for, by id. If it doesn't exist
    // (a stale link), the device stays empty and mounted() shows the 404.
    initForm() {
      const list = this.deviceList();
      const index = indexOfId(list, this.deviceId);
      if (index === -1) return;
      this.deviceIndex = index;
      this.device = list[index];
    },
    // Picks up fresh data for the device being shown after the list is
    // refetched. Leaves the view alone if the device has gone. keepEdits
    // keeps the form fields as they are on screen.
    syncCurrentDevice(keepEdits = false) {
      const list = this.deviceList();
      const index = indexOfId(list, this.device?.id);
      if (index === -1) return;
      this.deviceIndex = index;
      this.device = keepEdits
        ? keepFormFields(list[index], this.device)
        : list[index];
    },
    stepDevice(delta) {
      const list = this.deviceList();
      if (!list.length) return;
      this.deviceIndex = stepIndex(
        list,
        this.device?.id,
        this.deviceIndex,
        delta
      );
      this.device = list[this.deviceIndex];
    },
    unlockDevice() {
      this.unlockLoading = true;
      this.$axios
        .post(`/api/access/${this.deviceType}/${this.device.id}/unlock/`)
        .then(() => {
          this.$q.notify({
            message: this.$t('device.unlocked'),
          });
        })
        .catch(() => {
          this.$q.dialog({
            title: this.$t('error.error'),
            message: this.$t('device.requestFailed'),
          });
        })
        .finally(() => {
          this.unlockLoading = false;
        });
    },
    lockDevice() {
      this.lockLoading = true;
      this.$axios
        .post(`/api/access/${this.deviceType}/${this.device.id}/lock/`)
        .then(() => {
          this.$q.notify({
            message: this.$t('device.locked'),
          });
        })
        .catch(() => {
          this.$q.dialog({
            title: this.$t('error.error'),
            message: this.$t('device.requestFailed'),
          });
        })
        .finally(() => {
          this.lockLoading = false;
        });
    },
    rebootDevice() {
      this.rebootLoading = true;
      this.$axios
        .post(`/api/access/${this.deviceType}/${this.device.id}/reboot/`)
        .then(() => {
          this.$q.notify({
            message: this.$t('device.rebooted'),
          });
        })
        .catch(() => {
          this.$q.dialog({
            title: this.$t('error.error'),
            message: this.$t('device.requestFailed'),
          });
        })
        .finally(() => {
          this.rebootLoading = false;
        });
    },
    syncDevice() {
      this.syncLoading = true;
      this.$axios
        .post(`/api/access/${this.deviceType}/${this.device.id}/sync/`)
        .then(() => {
          this.$q.notify({
            message: this.$t('device.synced'),
          });
        })
        .catch(() => {
          this.$q.dialog({
            title: this.$t('error.error'),
            message: this.$t('device.requestFailed'),
          });
        })
        .finally(() => {
          this.syncLoading = false;
        });
    },
    removeDevice() {
      this.$q
        .dialog({
          title: this.$t('confirmRemove'),
          ok: 'Ok',
          cancel: 'Cancel',
        })
        .onOk(() => {
          this.removeLoading = true;
          this.$axios
            .delete(`/api/admin/${this.deviceType}/${this.device.id}/`)
            .then(() => {
              this.$router.push({ name: 'devices' });
            })
            .catch((error) => {
              this.removeLoading = true;
              this.$q.dialog({
                title: this.$t('error.error'),
                message: this.$t('error.requestFailed'),
              });
              throw error;
            })
            .finally(() => {
              this.removeLoading = false;
            });
        });
    },
    saveChange(field) {
      this.$refs.formRef.validate(false).then(() => {
        this.$refs.formRef.validate(false).then((result) => {
          if (result) {
            this.$axios
              .put(
                `/api/admin/${this.deviceType}/${this.device.id}/`,
                this.device
              )
              .then(() => {
                this.saved.error = false;
                this.saved[field] = true;
                setTimeout(() => {
                  this.saved[field] = false;
                }, 1500);
              })
              .catch(() => {
                this.syncCurrentDevice();
                this.saved.error = true;
                this.saved[field] = true;
                setTimeout(() => {
                  this.saved[field] = false;
                  this.saved.error = false;
                }, 1500);
              });
          }
        });
      });
    },
    // following method is REQUIRED
    // (don't change its name --> "show")
    show() {
      this.$refs.dialog.show();
    },

    // following method is REQUIRED
    // (don't change its name --> "hide")
    hide() {
      this.$refs.dialog.hide();
    },

    onDialogHide() {
      // required to be emitted
      // when QDialog emits "hide" event
      this.$emit('hide');
    },

    onOKClick() {
      // on OK, it is REQUIRED to
      // emit "ok" event (with optional payload)
      // before hiding the QDialog
      this.$emit('ok');
      // or with payload: this.$emit('ok', { ... })

      // then hiding dialog
      this.hide();
    },

    onNextClick() {
      this.stepDevice(1);
    },
    onPreviousClick() {
      this.stepDevice(-1);
    },

    membersWithRole(role) {
      return membersWithRole(this.device.authorisedMembers, role);
    },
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
    refreshInterlocks() {
      return this.getInterlocks().then(() => this.syncCurrentDevice());
    },
    openRoleAssign(role) {
      this.roleAssignRole = role;
      this.selectedRoleMembers = [];
      this.roleMemberOptions = [];
      this.roleAssignDialog = true;
    },
    onRoleMemberSearchEnter(event) {
      const action = enterAction(
        this.$refs.roleMemberSelect?.getOptionIndex() ?? -1,
        this.roleMembers.length > 0
      );
      if (action !== 'submit') return;
      event.preventDefault();
      this.confirmRoleAssign();
    },
    clearRoleMemberSearch() {
      // See InterlockManagePanel: resets the highlight a multiple select
      // leaves on the option just picked.
      this.$refs.roleMemberSelect?.updateInputValue('');
    },
    searchRoleMembers(val, update) {
      if (val.trim().length < 2) {
        update(() => {
          this.roleMemberOptions = [];
        });
        return;
      }
      this.$axios
        .get('/api/access/members/search/', {
          params: {
            q: val,
            exclude_interlock: this.device.id,
            // Members with plain access can still be made trainers.
            ...(this.roleAssignRole === 'trainer' && {
              exclude_role: 'trainer',
            }),
          },
        })
        .then((response) => {
          update(
            () => {
              this.roleMemberOptions = response.data;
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
            this.roleMemberOptions = [];
          });
        });
    },
    confirmRoleAssign() {
      if (this.assigning) return;
      this.assigning = true;
      const action =
        this.roleAssignRole === 'trainer' ? 'assign-trainer' : 'authorise';
      const deviceId = this.device.id;
      inSequence(this.roleMembers, (member) =>
        this.$axios.put(
          `/api/access/interlocks/${deviceId}/${action}/${member.id}/`
        )
      ).then((failed) => {
        this.assigning = false;
        this.roleAssignDialog = false;
        this.refreshInterlocks();
        if (failed) this.requestFailed();
      });
    },
    revokeRole(member, role) {
      const interlock = this.device;
      const action = role === 'trainer' ? 'revoke-trainer' : 'revoke';
      const keys =
        role === 'trainer' ? 'confirmRevokeTrainer' : 'confirmRevokeAccess';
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
              `/api/access/interlocks/${interlock.id}/${action}/${member.userId}/`
            )
            .then(() => this.refreshInterlocks())
            .catch(() => this.requestFailed());
        });
    },
  },
  computed: {
    ...mapGetters('adminTools', ['doors', 'interlocks', 'memberbucksDevices']),
    roleMembers() {
      return this.selectedRoleMembers ?? [];
    },
    roleAssignLabel() {
      return this.roleAssignRole === 'trainer'
        ? this.$t('access.assignTrainer')
        : this.$t('access.grantAccess');
    },
    deviceCount() {
      if (this.deviceType === 'doors') {
        return this.doors.length;
      } else if (this.deviceType === 'interlocks') {
        return this.interlocks.length;
      } else if (this.deviceType === 'memberbucks-devices') {
        return this.memberbucksDevices.length;
      } else return 0;
    },
    columnI18n() {
      let columns = [];
      if (this.deviceType === 'doors') {
        columns = [
          {
            name: 'name',
            label: this.$t('digitalId.fullName'),
            field: 'full_name',
            sortable: true,
          },
          {
            name: 'screenName',
            label: this.$t('tableHeading.screenName'),
            field: 'screen_name',
            sortable: true,
          },
          {
            name: 'totalSwipes',
            label: this.$t('access.totalSwipes'),
            field: 'total_swipes',
            sortable: true,
          },
          {
            name: 'lastSeen',
            label: this.$t('access.lastSwipe'),
            field: 'last_swipe',
            sortable: true,
            format: (val) => this.formatDate(val),
          },
        ];
      } else if (this.deviceType === 'interlocks') {
        columns = [
          {
            name: 'name',
            label: this.$t('digitalId.fullName'),
            field: 'full_name',
            sortable: true,
          },
          {
            name: 'screenName',
            label: this.$t('tableHeading.screenName'),
            field: 'screen_name',
            sortable: true,
          },
          {
            name: 'totalSwipes',
            label: this.$t('access.totalSwipes'),
            field: 'total_swipes',
            sortable: true,
          },
          {
            name: 'totalTime',
            label: this.$t('access.totalTime'),
            field: 'total_seconds',
            sortable: true,
            format: (val) => this.humanizeDurationOfSeconds(val),
          },
        ];
      } else if (this.deviceType === 'memberbucks-devices') {
        columns = [
          {
            name: 'name',
            label: this.$t('digitalId.fullName'),
            field: 'full_name',
            sortable: true,
          },
          {
            name: 'screenName',
            label: this.$t('tableHeading.screenName'),
            field: 'screen_name',
            sortable: true,
          },
          {
            name: 'totalPurchases',
            label: this.$t('memberbucks-devices.totalPurchases'),
            field: 'total_purchases',
            sortable: true,
          },
          {
            name: 'totalVolume',
            label: this.$t('memberbucks-devices.totalVolume'),
            field: 'total_volume',
            sortable: true,
            format: (val) => this.$n(val, 'currency', this.siteLocaleCurrency),
          },
        ];
      }

      return columns;
    },
    icons() {
      return icons;
    },
  },
};
</script>
