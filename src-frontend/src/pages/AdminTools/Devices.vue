<template>
  <q-page class="column flex content-center" style="width: 100%">
    <q-card
      class="q-mb-none q-tabs"
      style="background-color: transparent"
      :class="{ 'q-pb-lg': $q.screen.xs }"
    >
      <q-tabs
        v-model="tab"
        align="justify"
        narrow-indicator
        class="bg-primary text-white"
      >
        <q-tab name="doors" :label="$t('access.door', 2)" />
        <q-tab name="interlocks" :label="$t('access.interlock', 2)" />
        <q-tab name="memberbucks" :label="$t('access.memberbucksDevice', 2)" />
      </q-tabs>
      <q-separator />
      <q-tab-panels v-model="tab" animated>
        <q-tab-panel name="doors" class="full-width">
          <devices-list
            deviceChoice="doors"
            :tableData="doors"
            @openDevice="manageDevice"
          ></devices-list>
        </q-tab-panel>
        <q-tab-panel name="interlocks" style="width: 100%">
          <div class="row justify-end q-gutter-sm q-mb-md">
            <q-btn
              flat
              color="primary"
              :icon="icons.export"
              :label="$t('adminTools.exportCsv')"
              :loading="exportLoading"
              @click="exportAccessCsv"
            />
            <q-btn
              color="primary"
              :icon="icons.add"
              :label="$t('interlocks.create')"
              @click="openCreateInterlock"
            />
          </div>
          <devices-list
            deviceChoice="interlocks"
            :tableData="interlocks"
            @openDevice="manageDevice"
          ></devices-list>
        </q-tab-panel>
        <q-tab-panel name="memberbucks" style="width: 100%">
          <devices-list
            deviceChoice="memberbucks-devices"
            :tableData="memberbucksDevices"
            @openDevice="manageDevice"
          ></devices-list>
        </q-tab-panel>
      </q-tab-panels>
    </q-card>

    <q-dialog v-model="createDialog" persistent>
      <q-card style="min-width: 400px">
        <q-form @submit="submitCreateInterlock">
          <q-card-section>
            <div class="text-h6">{{ $t('interlocks.create') }}</div>
          </q-card-section>
          <q-card-section class="q-gutter-md">
            <q-input
              v-model="createForm.name"
              :label="$t('interlocks.name')"
              outlined
              autofocus
              maxlength="30"
              :rules="[required]"
            />
            <q-input
              v-model="createForm.description"
              :label="$t('interlocks.description')"
              outlined
              maxlength="500"
            />
            <q-input
              v-model="createForm.ipAddress"
              :label="$t('interlocks.ipAddress')"
              outlined
            />
            <q-input
              v-model="createForm.serialNumber"
              :label="$t('interlocks.serialNumber')"
              :hint="$t('interlocks.serialNumberHint')"
              outlined
              maxlength="50"
            />
          </q-card-section>
          <q-card-section v-if="createError" class="q-pt-none">
            <q-banner class="bg-negative text-white">{{
              createError
            }}</q-banner>
          </q-card-section>
          <q-card-actions align="right">
            <q-btn
              v-close-popup
              flat
              :label="$t('button.cancel')"
              :disable="createLoading"
            />
            <q-btn
              color="primary"
              type="submit"
              :label="$t('button.submit')"
              :loading="createLoading"
            />
          </q-card-actions>
        </q-form>
      </q-card>
    </q-dialog>
  </q-page>
</template>

<script>
import { exportFile } from 'quasar';
import { mapActions, mapGetters } from 'vuex';
import DevicesList from '@components/AdminTools/DevicesList.vue';
import DeviceDialog from '@components/AdminTools/DeviceDialog.vue';
import icons from '@icons';

export default {
  name: 'ManageDevices',
  components: { DevicesList },
  data() {
    return {
      tab: 'doors',
      interval: null,
      createDialog: false,
      exportLoading: false,
      createLoading: false,
      createError: '',
      createForm: {
        name: '',
        description: '',
        ipAddress: '',
        serialNumber: '',
      },
    };
  },
  computed: {
    ...mapGetters('adminTools', ['interlocks', 'doors', 'memberbucksDevices']),
    icons() {
      return icons;
    },
  },
  beforeMount() {
    this.getDoors();
    this.getInterlocks();
    this.getMemberbucksDevices();

    this.interval = setInterval(() => {
      this.getDoors();
      this.getInterlocks();
      this.getMemberbucksDevices();
    }, 30 * 1000);
  },
  beforeUnmount() {
    clearInterval(this.interval);
  },
  methods: {
    ...mapActions('adminTools', [
      'getInterlocks',
      'getDoors',
      'getMemberbucksDevices',
    ]),
    manageDevice(deviceId, deviceTypeStr) {
      this.$q
        .dialog({
          component: DeviceDialog,
          componentProps: {
            test: 'something',
            deviceType: deviceTypeStr,
            deviceId: String(deviceId),
          },
        })
        .onOk(() => {
          // console.log("OK");
        })
        .onCancel(() => {
          // console.log("Cancel");
        })
        .onDismiss(() => {
          // console.log("Called on OK or Cancel");
        });
    },
    required(value) {
      return (
        (typeof value === 'string' && value.trim() !== '') ||
        this.$t('validation.cannotBeEmpty')
      );
    },
    exportAccessCsv() {
      this.exportLoading = true;
      this.$axios
        .get('/api/admin/interlocks/export-csv/', { responseType: 'text' })
        .then((response) => {
          if (
            exportFile('interlock-access.csv', response.data, 'text/csv') !==
            true
          )
            throw new Error('download blocked');
        })
        .catch(() => {
          this.$q.notify({
            message: this.$t('error.downloadFailed'),
            color: 'negative',
            icon: 'warning',
          });
        })
        .finally(() => {
          this.exportLoading = false;
        });
    },
    openCreateInterlock() {
      this.createForm = {
        name: '',
        description: '',
        ipAddress: '',
        serialNumber: '',
      };
      this.createError = '';
      this.createDialog = true;
    },
    submitCreateInterlock() {
      this.createLoading = true;
      this.createError = '';
      this.$axios
        .post('/api/admin/interlocks/', this.createForm)
        .then(() => {
          this.createDialog = false;
          this.$q.notify({ message: this.$t('interlocks.createSuccess') });
          return this.getInterlocks();
        })
        .catch((e) => {
          const errors = e.response?.status === 400 ? e.response.data : null;
          this.createError = errors
            ? Object.values(errors).flat().join(' ')
            : this.$t('interlocks.createFail');
        })
        .finally(() => {
          this.createLoading = false;
        });
    },
  },
};
</script>
