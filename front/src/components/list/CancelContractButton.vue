<script setup lang="ts">
import BButton from "@/components/BButton.vue";
import { Dialog as FDialog, createResource } from "frappe-ui";
import { ref } from "vue";

const props = defineProps<{ name: string }>();
const emits = defineEmits(["done"]);
const modal = ref(false);

const res = createResource({
  url: "bookings.bookings.web_form.booking_contract.booking_contract.terminate_contract",
  makeParams() {
    return { contract: props.name };
  },
});

async function terminate() {
  await res.fetch();
  modal.value = false;
  emits("done");
}
</script>

<template>
  <BButton @click="modal = true">Résilier…</BButton>
  <FDialog v-model="modal" :options="{ title: 'Résilier le contrat ?' }">
    <template #body-content>
      {{ name }}

      <div class="flex justify-end gap-2">
        <BButton :disabled="res.loading" variant="soft" @click="modal = false">
          Ne rien faire
        </BButton>
        <BButton
          :loading="res.loading"
          leading-icon="file-minus"
          theme="red"
          @click="terminate"
        >
          Résilier
        </BButton>
      </div>
    </template>
  </FDialog>
</template>
