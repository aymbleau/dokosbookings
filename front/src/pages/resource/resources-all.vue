<script setup lang="ts">
import { BHeader, BLayout, BLayoutGrid, BLayoutPage } from "@/dokos-ui";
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

      <BLayoutGrid>
        <BResourceCard v-for="itm in data" :itm="itm" />
      </BLayoutGrid>
    </BLayoutPage>
  </BLayout>
</template>
