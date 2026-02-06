<script setup lang="ts">
defineProps<{ n: number; owned: boolean }>();
</script>

<template>
  <template v-if="!n && owned">0 place</template>
  <template v-else-if="!n">Indisponible</template>
  <template v-else-if="n == 1">1 restant</template>
  <template v-else>{{ n }} restants</template>
</template>
