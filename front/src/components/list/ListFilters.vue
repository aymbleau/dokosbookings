<script setup lang="ts" generic="T extends Record<string, object>">
import { ref, watch } from "vue"
import AppLinkGroup from "./AppLinkGroup.vue"
import BIcon from "../BIcon.vue";
import BButton from "../BButton.vue";

type filter_t = {
  key?: string
  label: string
  filters?: any
}

const props = defineProps<{ resource: any, filters: filter_t[] }>()

const activeFilterKey = ref(getKey(props.filters[0]))

watch(activeFilterKey, (key) => {
  props.resource.update({
    start: 0,
    filters: props.filters.find((filter) => getKey(filter) === key)?.filters ?? {},
  })
  props.resource.fetch()
}, { immediate: true })

function btnProps(filter: filter_t) {
  return {
    theme: activeFilterKey.value == getKey(filter) ? 'primary' : 'white',
    size: "sm",
  } as const
}

function getKey(filter: filter_t) {
  return filter.key ?? filter.label
}
</script>

<template>
  <div class="flex flex-wrap gap-4 items-center">
    <AppLinkGroup class="border-2 rounded">
      <BButton v-for="filter in filters" v-bind="btnProps(filter)" @click="activeFilterKey = getKey(filter)">
        {{ filter.label }}
      </BButton>
    </AppLinkGroup>

    <BIcon name="loader" :size="4" v-if="resource.list?.loading" class="motion-safe:animate-spin" aria-label="Loading…" />
  </div>
</template>
