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

// Extract unique values from the specified filter key
const availableFilters = computed(() => {
  if (!props.items) return [];
  const values = new Set<string>();
  props.items.forEach((item) => {
    const value = item[props.filterKey];
    if (value) {
      values.add(value);
    }
  });
  return Array.from(values).sort();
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

function isFilterActive(filter: string): boolean {
  return selectedFilters.value.includes(filter);
}

function handleToggle(filter: string): void {
  const index = selectedFilters.value.indexOf(filter);
  if (index > -1) {
    selectedFilters.value.splice(index, 1);
  } else {
    selectedFilters.value.push(filter);
  }
}
</script>

<template>
  <div class="flex flex-wrap gap-2 mb-4">
    <Badge
      v-for="filter in availableFilters"
      :key="filter"
      :variant="isFilterActive(filter) ? 'solid' : 'subtle'"
      theme="gray"
      size="lg"
      :label="filter"
      @click="handleToggle(filter)"
      class="cursor-pointer hover:opacity-80 transition-opacity"
    >
      {{ filter }}
    </Badge>
  </div>
</template>