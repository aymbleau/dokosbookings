<script setup lang="ts">
import BButton from "@/dokos-ui/components/buttons/BButton.vue";
import BHoverBadge from "@/dokos-ui/components/chips/BHoverBadge.vue";

defineProps<{
  label: string;
  icon: string;
}>();
</script>

<template>
  <BHoverBadge :label="label">
    <BButton
      variant="ghost"
      size="lg"
      :leading-icon="icon"
      :title="label"
      v-bind="$attrs"
    >
      <span class="sr-only"> {{ label }} : </span>
      <span class="flex-1 font-semibold">
        <slot />
      </span>
    </BButton>
  </BHoverBadge>
</template>
