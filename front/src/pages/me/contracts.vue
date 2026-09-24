<script setup lang="ts">
import { BHeader, BLayout, BLayoutPage } from "@/dokos-ui";
import BListOfContracts from "@/components/list/BListOfContracts.vue";
import BListOfSubscriptions from "@/components/list/BListOfSubscriptions.vue";
import { useCommitmentsLabel, useCommitmentsSummary } from "@/composables/useCommitments";
import { usePortalSettings } from "@/composables/settings";

const bps = usePortalSettings();
const summary = useCommitmentsSummary();
const title = useCommitmentsLabel();
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader :title="title" />
      <main>
        <p
          v-if="summary.data && !summary.data.contracts && !summary.data.subscriptions"
          class="text-base text-gray-600"
        >
          {{ __("You have no contracts or subscriptions in progress.") }}
        </p>
        <div class="flex flex-col gap-3">
          <BListOfContracts v-if="bps?.contracts_enabled" />
          <BListOfSubscriptions />
        </div>
      </main>
    </BLayoutPage>
  </BLayout>
</template>
