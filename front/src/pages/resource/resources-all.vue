<script setup lang="ts">
import {
  BHeader,
  BHeaderActions,
  BLayout,
  BLayoutGrid,
  BLayoutPage,
} from "@/dokos-ui";
import BResourceCard from "@/components/BResourceCard.vue";
import BBadgeFilters from "@/components/BBadgeFilters.vue";
import { useCachedResource } from "@/composables/resource";
import { website_item_t } from "@/types";
import { ref } from "vue";

const { data } = useCachedResource<website_item_t[]>(
  "bookings.ui.api.list_resources",
);

// Filtered resources from the filter component
const filteredResources = ref<website_item_t[]>([]);

function handleFiltered(items: website_item_t[]) {
  filteredResources.value = items;
}
</script>

<template>
  <BLayout>
    <BLayoutPage v-if="data">
      <BHeader title="Réserver" :back-to="{ name: 'Home' }">
        <BHeaderActions>
          <BButton
            theme="primary"
            leading-icon="calendar"
            :to="{ name: 'My Bookings' }"
          >
            Voir mes réservations
          </BButton>
        </BHeaderActions>
      </BHeader>
      <BBadgeFilters
        :items="data"
        filter-key="item_group"
        @filtered="handleFiltered"
      />
      <BLayoutGrid>
        <BResourceCard v-for="itm in filteredResources" :itm="itm" />
      </BLayoutGrid>
    </BLayoutPage>
  </BLayout>
</template>
