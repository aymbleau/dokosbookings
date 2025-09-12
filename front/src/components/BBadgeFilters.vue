<script setup lang="ts">
import { Badge } from "frappe-ui";
import { ref, computed, watch } from "vue";

const props = defineProps<{
  items: any[];
  filterKey: string;
}>();

const emit = defineEmits<{
  filtered: [items: any[]];
}>();

// Filter state management
const selectedFilters = ref<string[]>([]);

// Extract unique values from the specified filter key with counts
const availableFilters = computed(() => {
  if (!props.items) return [];
  const counts = new Map<string, number>();
  props.items.forEach((item) => {
    const value = item[props.filterKey];
    if (value) {
      counts.set(value, (counts.get(value) || 0) + 1);
    }
  });
  return Array.from(counts.entries())
    .map(([value, count]) => ({ value, count }))
    .sort((a, b) => a.value.localeCompare(b.value));
});

// Filter items based on selected filters
const filteredItems = computed(() => {
  if (!props.items || selectedFilters.value.length === 0) {
    return props.items || [];
  }
  return props.items.filter((item) => 
    selectedFilters.value.includes(item[props.filterKey])
  );
});

// Watch filtered items and emit changes
watch(filteredItems, (newItems) => {
  emit('filtered', newItems);
}, { immediate: true });

function isFilterActive(filterValue: string): boolean {
  return selectedFilters.value.includes(filterValue);
}

function handleToggle(filterValue: string): void {
  const index = selectedFilters.value.indexOf(filterValue);
  if (index > -1) {
    selectedFilters.value.splice(index, 1);
  } else {
    selectedFilters.value.push(filterValue);
  }
}
</script>

<template>
  <div class="flex flex-wrap gap-2 mb-4">
    <Badge
      v-for="filter in availableFilters"
      :key="filter.value"
      :variant="isFilterActive(filter.value) ? 'solid' : 'subtle'"
      theme="gray"
      size="lg"
      :label="`${filter.value} (${filter.count})`"
      @click="handleToggle(filter.value)"
      class="cursor-pointer hover:opacity-80 transition-opacity"
    >
      {{ filter.value }} ({{ filter.count }})
    </Badge>
  </div>
</template>