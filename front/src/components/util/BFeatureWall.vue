<script setup lang="ts">
import { BButton } from '@/dokos-ui';

withDefaults(defineProps<{
  enabled?: boolean
  as?: string
  redirect_to_login?: boolean
}>(), {
  enabled: false,
  as: "div",
  redirect_to_login: true
})
</script>

<template>
  <component :is="as" :class="enabled && 'relative overflow-clip rounded-sm'">
    <div :class="enabled && 'blur-sm'">
      <slot />
    </div>
    <RouterLink v-if="enabled && redirect_to_login" :to="{ name: 'Login' }" v-bind="$attrs" class="absolute inset-0 bg-black/25 backdrop-blur-sm grid place-items-center place-content-center gap-1">
      <BButton as="div" size="lg" theme="white" trailing-icon="arrow-right" class="shadow-2xl">
        <slot name="warning">
          <span><u>Connectez-vous</u> pour accéder à cette fonctionnalité</span>
        </slot>
      </BButton>
    </RouterLink>
    <div v-else-if="enabled" class="absolute inset-0 bg-black/25 backdrop-blur-sm grid place-items-center place-content-center gap-1">
      <BButton as="div" size="lg" theme="white" class="shadow-2xl">
        <slot name="warning">
          <span>Vous n'avez pas les autorisations nécessaires pour réserver cette ressource</span>
        </slot>
      </BButton>
    </div>
  </component>
</template>
