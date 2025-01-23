<script setup>
import { onActivated } from "vue"
// import App404 from "./App404.vue"
// import AppCard from "./AppCard.vue"

const props = defineProps({
  resource: {
    type: Object,
    required: true,
  },
  title: {
    type: String,
    default: "",
  },
  noLoading: {
    type: Boolean,
    default: false,
  },
  noRefresh: {
    type: Boolean,
    default: false,
  },
})

// Automatically refresh list when mounting component and changing route (when using KeepAlive)
onActivated(() => {
  if (!props.noRefresh && !props.resource.loading) {
    props.resource.fetch()
  }
})
</script>

<template>
  <!-- <Transition>
    <AppCard variant="soft" v-if="resource.loading && !props.noLoading">
      Loading…
    </AppCard>
  </Transition>

  <Transition>
    <App404 v-if="resource.error" :title="props.title ?? 'Unable to retrieve data'" class="whitespace-pre-wrap">
      {{ resource.error?.messages?.join("\n") || resource.error }}
    </App404>
  </Transition> -->
</template>
