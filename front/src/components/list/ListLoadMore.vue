<script setup>
defineProps(["resource"])
</script>

<template>
  <div class="text-center">
    <BButton v-if="resource?.hasNextPage && !resource.list.loading" @click="resource.next()">
      {{ __("Show more") }}
    </BButton>
  </div>
</template>
