<script setup lang="ts">
import BButton from '../BButton.vue';

withDefaults(defineProps<{
  enabled?: boolean
  as?: string
}>(), {
  enabled: false,
  as: "div",
})
</script>

<template>
  <component :is="as" :class="enabled && 'relative overflow-clip rounded-sm'">
    <div :class="enabled && 'blur-sm'">
      <slot />
    </div>
    <RouterLink v-if="enabled" :to="{ name: 'Login' }" v-bind="$attrs" class="absolute inset-0 bg-black/25 backdrop-blur-sm grid place-items-center place-content-center gap-1">
      <BButton as="div" size="lg" theme="white" trailing-icon="arrow-right" class="shadow-2xl">
        <slot name="warning">
          <span><u>Connectez-vous</u> pour accéder à cette fonctionnalité</span>
        </slot>
      </BButton>
    </RouterLink>
  </component>
</template>
