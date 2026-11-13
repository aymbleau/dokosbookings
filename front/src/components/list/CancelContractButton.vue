<script setup lang="ts">
import { formatDate, formatDateShort, ymd } from "@/composables/datetime";
import { BButton, BInput } from "@/dokos-ui";
import { watchImmediate } from "@vueuse/core";
import { Dialog as FDialog, createResource } from "frappe-ui";
import { computed, ref, watch } from "vue";

const props = defineProps<{ name: string }>();
const emits = defineEmits(["done"]);
const modal = ref(false);

const termDateRes = createResource({
  url: "bookings.ui.api_handlers.contract.get_minimum_termination_date",
  makeParams() {
    return { name: props.name };
  },
});

const termDate = ref("");

watchImmediate(
  () => props.name,
  (v) => {
    if (v) {
      termDateRes.fetch();
    }
  },
);
watch(
  () => termDateRes.data,
  (v) => {
    atDate.value = v;
    termDate.value = v;
  },
);

const atDateDate = ref(new Date());
const atDate = computed<string>({
  get() {
    return ymd(atDateDate.value);
  },
  set(v: string) {
    atDateDate.value = new Date(v);
  },
});

const res = createResource({
  url: "bookings.bookings.web_form.booking_contract.booking_contract.terminate_contract",
  makeParams() {
    return { contract: props.name, at_date: atDate.value };
  },
});

async function terminate() {
  await res.fetch();
  modal.value = false;
  emits("done");
}
</script>

<template>
  <BButton variant="soft" theme="red" @click="modal = true">{{ __("Terminate…") }}</BButton>
  <FDialog v-model="modal" :options="{ title: __('Terminate contract?') }">
    <template #body-content>
      <p
        class="mb-4"
        v-html="
          __('Your contract can be terminated from <em>{0}</em>.', [
            formatDate(new Date(termDate), { refDate: new Date('0001-01-01') }),
          ])
        "
      />

      <p class="mb-4">{{ __("Contract ID: {0}", [name]) }}</p>

      <p class="mb-4">
        <BInput
          :label="__('Termination date')"
          v-model="atDate"
          type="date"
          :min="termDate"
          required
        />
      </p>

      <div class="flex justify-end gap-2">
        <BButton :disabled="res.loading" variant="soft" @click="modal = false">
          {{ __("Do nothing") }}
        </BButton>
        <BButton
          :loading="res.loading"
          leading-icon="file-minus"
          theme="red"
          @click="terminate"
        >
          {{ __("Terminate on {0}", [formatDateShort(atDateDate)]) }}
        </BButton>
      </div>
    </template>
  </FDialog>
</template>
