<script setup lang="ts">
import BButton from "@/dokos-ui/components/buttons/BButton.vue";
import BIcon from "@/dokos-ui/components/chips/BIcon.vue";

const props = defineProps<{
  icon?: string;
  title?: string;
}>();
</script>

<template>
  <BButton size="xl" variant="outline" v-bind="$attrs" class="BButtonCard">
    <template #body>
      <div class="BButtonCard__body gap-x-2" :class="$slots.default && 'gap-y-2'">
        <div style="grid-area: title" class="font-bold self-center">
          {{ title }}
        </div>
        <div style="grid-area: body" class="text-lg">
          <slot></slot>
        </div>
        <div v-if="icon" aria-hidden="true" style="grid-area: icon" class="-ml-2">
          <BIcon :name="icon" :size="8" />
        </div>
      </div>
    </template>
  </BButton>
</template>

<style>
.BButtonCard:hover .BButtonCard__body >:first-child {
  text-decoration: 2px solid underline;
}
.BButtonCard__body {
  display: grid;
  grid-template-areas: "icon title" "body body";
  grid-template-columns: auto 1fr;
}
</style>
