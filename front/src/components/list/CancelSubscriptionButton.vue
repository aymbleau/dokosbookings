<script setup lang="ts">
import { formatDate } from "@/composables/datetime";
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
  <BButton variant="soft" theme="red" @click="modal = true">Résilier…</BButton>
  <FDialog v-model="modal" :options="{ title: 'Résilier l\'abonnement ?' }">
    <template #body-content>
      <p class="mb-4">
        Votre abonnement prendra fin le
        <em>{{ formatDate(new Date(endDate), { refDate: new Date("0001-01-01") }) }}</em>,
        à la fin de la période en cours. Aucune nouvelle facture ne sera émise après cette date.
      </p>

      <div class="flex justify-end gap-2">
        <BButton :disabled="res.loading" variant="soft" @click="modal = false">
          Ne rien faire
        </BButton>
        <BButton :loading="res.loading" leading-icon="file-minus" theme="red" @click="cancel">
          Résilier
        </BButton>
      </div>
    </template>
  </FDialog>
</template>
