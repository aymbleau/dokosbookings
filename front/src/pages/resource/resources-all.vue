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
import BResourceSearch from "@/components/BResourceSearch.vue";
import { filterBySearch } from "@/composables/search";
import { useCachedResource } from "@/composables/resource";
import { RESOURCE_SEARCH_FIELDS, website_item_t } from "@/types";
import { computed, ref } from "vue";

const { data } = useCachedResource<website_item_t[]>(
  "bookings.ui.api.list_resources",
);

// Filtered resources from the filter component
const filteredResources = ref<website_item_t[]>([]);

function handleFiltered(items: website_item_t[]) {
  filteredResources.value = items;
}

const searchQuery = ref("");
const searchedResources = computed(() =>
  filterBySearch(filteredResources.value, searchQuery.value, RESOURCE_SEARCH_FIELDS),
);
</script>

<template>
  <BLayout>
    <BLayoutPage v-if="data">
      <BHeader :title="__('Book')" :back-to="{ name: 'Home' }">
        <BHeaderActions>
          <BButton
            theme="primary"
            leading-icon="calendar"
            :to="{ name: 'My Bookings' }"
          >
            {{ __("View my bookings") }}
          </BButton>
        </BHeaderActions>
      </BHeader>
      <BResourceSearch
        v-model="searchQuery"
        :result-count="searchedResources.length"
      />
      <BBadgeFilters
        :items="data"
        filter-key="item_group"
        @filtered="handleFiltered"
      />
      <BLayoutGrid>
        <BResourceCard v-for="itm in searchedResources" :itm="itm" />
      </BLayoutGrid>
    </BLayoutPage>
  </BLayout>
</template>
