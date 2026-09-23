<script setup lang="ts">
import { formatDateWithYear } from "@/composables/datetime";
import { BButton } from "@/dokos-ui";
import { Dialog as FDialog, createResource } from "frappe-ui";
import { ref } from "vue";

const props = defineProps<{ name: string; endDate: string }>();
const emits = defineEmits(["done"]);
const modal = ref(false);

const res = createResource({
  url: "bookings.ui.api_handlers.subscription.cancel_subscription",
  makeParams() {
    return { name: props.name };
  },
});

async function cancel() {
  await res.fetch();
  modal.value = false;
  emits("done");
}
</script>

<template>
  <BButton variant="soft" theme="red" @click="modal = true">{{ __("Terminate…") }}</BButton>
  <FDialog v-model="modal" :options="{ title: __('Terminate subscription?') }">
    <template #body-content>
      <p class="mb-4">
        {{
          __(
            "Your subscription will end on {0}, at the end of the current period. No new invoice will be issued after that date.",
            [formatDateWithYear(endDate)],
          )
        }}
      </p>

      <div class="flex justify-end gap-2">
        <BButton :disabled="res.loading" variant="soft" @click="modal = false">
          {{ __("Do nothing") }}
        </BButton>
        <BButton :loading="res.loading" leading-icon="file-minus" theme="red" @click="cancel">
          {{ __("Terminate") }}
        </BButton>
      </div>
    </template>
  </FDialog>
</template>
