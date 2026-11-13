<script setup lang="ts">
import BSignContract from "@/components/widgets/BSignContract.vue";
import { useResource } from "@/composables/resource";
import { BAlert, BButton, BHeader, BHeaderActions, BLayout, BLayoutPage } from "@/dokos-ui";
import { computed, ref } from "vue";

const props = defineProps<{ id: string }>();
const loaded = ref(false);
const showSign = ref(true);

const { data: doc } = useResource(
  "bookings.ui.api.get_contract",
  computed(() => ({
    name: props.id,
  })),
);

const isContractPendingSignature = (doc) =>
  doc?.status == "Pending" || doc?.status == "Pending Signature";

const pending = computed(() => isContractPendingSignature(doc.value));
const signing = computed(() => pending.value && showSign.value);
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader :title="__('My contract')">
        <BHeaderActions>
          <BButton
            v-if="pending && doc?.can_sign && !showSign"
            theme="green"
            trailing-icon="pen-tool.-rotate-90"
            @click="showSign = true"
          >
            {{ __("Sign the contract") }}
          </BButton>
          <BButton
            v-if="!pending && doc?.print_url"
            :href="doc.print_url"
            theme="blue"
            leading-icon="download"
            variant="soft"
          >
            {{ __("Download") }}
          </BButton>
        </BHeaderActions>
      </BHeader>
      <main>
        <BSignContract
          v-if="doc && signing"
          :doc="doc"
          @close="showSign = false"
        />
        <BAlert v-if="pending && !showSign && doc?.can_sign" theme="yellow">
          {{ __("This contract is waiting for your signature.") }}
        </BAlert>
        <template v-if="!signing && doc?.print_url">
          <BAlert v-if="!loaded" icon="loader.motion-safe:animate-spin">
            {{ __("Loading the contract…") }}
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
