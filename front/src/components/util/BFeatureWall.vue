<script setup lang="ts">
import { BButton } from '@/dokos-ui';

withDefaults(defineProps<{
  enabled?: boolean
  soft?: boolean
  as?: string
  redirect_to_login?: boolean
}>(), {
  enabled: false,
  soft: false,
  as: "div",
  redirect_to_login: true
})
</script>

<template>
  <component :is="as" v-if="!enabled">
    <slot />
  </component>
  <component :is="as" v-else-if="soft" class="cursor-not-allowed">
    <RouterLink class="cursor-default" :to="{ name: 'Login' }">
      <BButton size="lg" theme="white" trailing-icon="arrow-right" class="mb-4 shadow-2xl">
        <slot name="warning">
          <span><u>Connectez-vous</u> pour accéder à cette fonctionnalité</span>
        </slot>
      </BButton>
    </RouterLink>

    <div class="pointer-events-none" inert>
      <slot />
    </div>
  </component>
  <component v-else :is="as" class="relative overflow-clip rounded-sm">
    <div class="blur-sm">
      <slot />
    </div>
    <RouterLink v-if="redirect_to_login" :to="{ name: 'Login' }" v-bind="$attrs" class="absolute inset-0 bg-black/25 backdrop-blur-sm grid place-items-center place-content-center gap-1">
      <BButton as="div" size="lg" theme="white" trailing-icon="arrow-right" class="shadow-2xl">
        <slot name="warning">
          <span><u>Connectez-vous</u> pour accéder à cette fonctionnalité</span>
        </slot>
      </BButton>
    </RouterLink>
    <div v-else class="absolute inset-0 bg-black/25 backdrop-blur-sm grid place-items-center place-content-center gap-1">
      <BButton as="div" size="lg" theme="white" class="shadow-2xl">
        <slot name="warning">
          <span>Vous n'avez pas les autorisations nécessaires pour réserver cette ressource</span>
        </slot>
      </BButton>
    </div>
  </component>
</template>
