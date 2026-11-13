<script setup lang="ts">
import { payment_method_t, Resource } from "@/types";
import { createResource, Dialog as FDialog } from "frappe-ui";
import { BButton } from "@/dokos-ui";
import { ref } from "vue";

const emits = defineEmits(["change"]);
const dialog = ref(false);

const props = defineProps<{
  id: string;
  payment_method: string;
}>();
const res: Resource<any> = createResource({
  url: "bookings.ui.api.delete_payment_method",
});
async function doDelete() {
  await res.fetch({ id: props.id });
  dialog.value = false;
  emits("change");
}
</script>

<template>
  <article class="flex flex-col shadow border rounded p-1 aspect-[3]">
    <div class="font-bold px-1">{{ __("Bank card") }}</div>
    <div class="mt-auto flex items-center justify-end">
      <BButton
        theme="red"
        variant="soft"
        leading-icon="x"
        @click="dialog = true"
      >
        {{ __("Delete…") }}
      </BButton>
    </div>
    <FDialog
      v-model="dialog"
      :options="{ title: __('Delete this payment method') }"
    >
      <template #body-content>
        <p class="bg-red-500/10 rounded p-2 mb-4 font-medium">
          {{ __("This payment method will be permanently removed from your customer account.") }}
        </p>
        <div class="flex justify-end flex-wrap-reverse gap-2">
          <BButton
            variant="soft"
            leading-icon="arrow-left"
            :loading="res.loading"
            @click="dialog = false"
          >
            {{ __("Do nothing") }}
          </BButton>
          <BButton
            theme="red"
            leading-icon="trash-2"
            :loading="res.loading"
            @click="doDelete"
          >
            {{ __("Yes, delete permanently") }}
          </BButton>
        </div>
      </template>
    </FDialog>
  </article>
</template>
