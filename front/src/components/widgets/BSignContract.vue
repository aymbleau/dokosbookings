<script setup lang="ts">
import { formatDateTime } from "@/composables/datetime";
import { session } from "@/composables/session";
import { useNow } from "@vueuse/core";
import { createResource } from "frappe-ui";
import { ref } from "vue";
import BAlert from "../BAlert.vue";
import BButton from "../BButton.vue";
import BInput from "../BInput.vue";
import { useRouter } from "vue-router";

const props = defineProps<{ doc: any }>();
const router = useRouter();
const loaded = ref(false);
const redirecting = ref(false);
const now = useNow({ interval: 1000 });

const sign = createResource({
  url: "bookings.ui.api.sign_contract",
  makeParams() {
    return {
      name: props.doc?.name,
    };
  },
  onSuccess(res) {
    redirecting.value = true;
    if (res?.redirect) {
      location.assign(res?.redirect);
    } else {
      router.replace({ name: "Contracts" });
    }
  },
});
</script>

<template>
  <div class="fixed inset-0 z-40 bg-black/20 backdrop-blur-sm"></div>
  <div
    class="fixed inset-0 z-50 w-auto h-auto m-[5vmin] bg-white shadow-sm rounded"
  >
    <div
      class="h-full w-full BSignContract__content lg:grid flex flex-col p-[2vmin] gap-x-8 gap-y-4 overflow-y-auto"
    >
      <div class="col-span-2">
        <h2 class="text-lg font-semibold">
          Signature du contrat &mdash; {{ doc.name }}
        </h2>
        <!-- <div class="text-sm mt-1"> Utilisez le bouton de signature en bas de page pour signer le contrat. </div> -->
      </div>
      <div class="basis-[512px] w-full h-full">
        <BAlert
          v-if="!loaded"
          class="w-full h-full justify-center"
          icon="loader.motion-safe:animate-spin"
        >
          Chargement du contrat en cours…
        </BAlert>
        <iframe
          v-show="loaded"
          class="rounded-sm w-full h-full"
          @load="loaded = true"
          :src="doc.print_url"
          loading="eager"
        />
      </div>
      <div class="basis-[256px] lg:w-[256px] flex flex-col gap-2 items-center">
        <div class="space-y-5">
          <p>Le contrat sera signé avec les informations suivantes.</p>
          <BInput label="Signataire" :model-value="session.user" readonly />
          <BInput
            label="Date de signature"
            :model-value="formatDateTime(now, 'no')"
            readonly
          />
        </div>

        <br />

        <div
          v-if="!redirecting"
          class="flex flex-col gap-2 items-center bg-green-100 -mx-2 p-2 rounded"
        >
          <p>Cliquez sur le bouton ci-dessous pour signer le contrat :</p>

          <BButton
            :loading="sign.loading || !loaded"
            @click="sign.submit()"
            size="lg"
            theme="green"
            trailing-icon="pen-tool.-rotate-90"
          >
            Signer le contrat
          </BButton>
        </div>
        <BAlert theme="green" icon="loader.motion-safe:animate-spin" v-else>
          Redirection en cours
        </BAlert>

        <div class="mt-auto">
          <BButton :href="doc.print_url" variant="text">
            Un problème d'affichage ? Consulter le contrat dans un nouvel onglet
          </BButton>
        </div>
      </div>
    </div>
  </div>
</template>

<style>
.BSignContract__content {
  grid-template-rows: auto 1fr;
  grid-template-columns: 1fr auto;
}
</style>
