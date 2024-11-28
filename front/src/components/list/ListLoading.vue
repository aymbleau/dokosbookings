<script setup>
import { onMounted } from "vue"
// import App404 from "./App404.vue"
// import AppCard from "./AppCard.vue"

const props = defineProps(["resource"])

// Automatically refresh list when mounting component and changing route (when using KeepAlive)
onMounted(() => {
  if (!props.resource.list.loading) {
    props.resource.fetch()
  }
})
</script>

<template>
  <!-- <AppCard variant="soft" v-if="!resource.data?.length && resource.list.loading">
    Loading…
  </AppCard>

  <App404 v-if="!resource.data?.length && resource.list?.error" title="Unable to retrieve list">
    {{ resource.list.error }}
  </App404> -->
</template>
