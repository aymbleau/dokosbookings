<script setup>
import BCartButton from "@/components/BCartButton.vue";
import BLayoutBrand from "@/components/BLayoutBrand.vue";
import BTeamSwitcher from "@/components/BTeamSwitcher.vue";
import { isGuest } from "@/composables/session";
import BButton from "@/dokos-ui/components/buttons/BButton.vue";
import BSidebarToggle from "@/dokos-ui/components/buttons/BSidebarToggle.vue";
</script>

<template>
  <BSidebarToggle />
  <a href="/" class="truncate mr-auto">
    <BLayoutBrand />
  </a>

  <BButton v-if="isGuest()" theme="primary" :to="{ name: 'Login' }">
    Se connecter
  </BButton>
  <template v-else>
    <BTeamSwitcher class="shrink-0" />
    <BCartButton class="shrink-0" />
    <BButton
      class="shrink-0"
      leading-icon="user"
      variant="soft"
      :to="{ name: 'Account' }"
      aria-label="Mon compte"
    />
  </template>
</template>
