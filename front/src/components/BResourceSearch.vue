<script setup lang="ts">
const query = defineModel<string>({ default: "" });
const props = defineProps<{ resultCount?: number }>();
const id = "resource-search-" + Math.random().toString(36).slice(2, 10);
</script>

<template>
  <div class="mb-4 flex flex-col gap-1">
    <label :for="id" class="sr-only">{{ __("Search a resource") }}</label>
    <div class="relative w-full max-w-md">
      <LucideSearch
        aria-hidden="true"
        class="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-500 pointer-events-none"
      />
      <input
        :id="id"
        v-model="query"
        type="search"
        autocomplete="off"
        :placeholder="__('Search a resource…')"
        class="w-full pl-9 pr-3 py-2 border border-gray-300 rounded-lg text-sm bg-white focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--theme-primary,#1976d2)]"
      />
    </div>
    <p class="sr-only" aria-live="polite">
      <template v-if="query">{{ __("{0} resources found", [props.resultCount ?? 0]) }}</template>
    </p>
    <p v-if="query && !props.resultCount" class="text-sm text-gray-700">
      {{ __("No resource matches your search.") }}
    </p>
  </div>
</template>
