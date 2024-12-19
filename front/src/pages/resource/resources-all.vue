<script setup lang="ts">
import BHeader from "@/components/BHeader.vue";
import BLayout from "@/components/BLayout.vue";
import BLayoutBasicGrid from "@/components/BLayoutBasicGrid.vue";
import BLayoutPage from "@/components/BLayoutPage.vue";
import BResourceCard from "@/components/BResourceCard.vue";
import { useCachedResource } from "@/composables/resource";
import { website_item_t } from "@/types";

const { data } = useCachedResource<website_item_t[]>(
  "bookings.ui.api.list_resources",
);
</script>

<template>
  <BLayout>
    <BLayoutPage v-if="data">
      <BHeader title="Réserver" :back-to="{ name: 'Home' }" />

      <BLayoutBasicGrid>
        <BResourceCard v-for="itm in data" :itm="itm" />
      </BLayoutBasicGrid>
    </BLayoutPage>
  </BLayout>
</template>
