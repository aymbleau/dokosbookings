<script setup lang="ts">
import BButton from "@/components/BButton.vue";
import BHeader from "@/components/BHeader.vue";
import BHeaderActions from "@/components/BHeaderActions.vue";
import BLayout from "@/components/BLayout.vue";
import BLayoutPage from "@/components/BLayoutPage.vue";
import BSignContract from "@/components/widgets/BSignContract.vue";
import { useResource } from "@/composables/resource";
import { computed, ref } from "vue";

const props = defineProps<{ id: string }>();
const loaded = ref(false);

const { data: doc } = useResource(
  "bookings.ui.api.get_contract",
  computed(() => ({
    name: props.id,
  })),
);

const isContractPendingSignature = (doc) =>
  doc?.status == "Pending" || doc?.status == "Pending Signature";

const pending = computed(() => isContractPendingSignature(doc.value));
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader title="Mon contrat">
        <BHeaderActions>
          <BButton
            v-if="!pending && doc?.print_url"
            :href="doc.print_url"
            theme="blue"
            leading-icon="download"
            variant="soft"
          >
            Télécharger
          </BButton>
        </BHeaderActions>
      </BHeader>
      <main>
        <BSignContract v-if="doc && pending" :doc="doc" />
        <template v-if="!pending && doc?.print_url">
          <BAlert v-if="!loaded" icon="loader.motion-safe:animate-spin">
            Chargement du contrat en cours…
          </BAlert>
          <iframe
            v-show="loaded"
            class="rounded-sm w-full h-[70vh]"
            @load="loaded = true"
            :src="doc.print_url"
            loading="eager"
          />
        </template>
      </main>
    </BLayoutPage>
  </BLayout>
</template>
