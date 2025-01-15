<script setup>
import { isGuest } from "@/composables/session";
import BButton from "./BButton.vue";
import BCartButton from "./BCartButton.vue";
import BSidebarToggle from "./BSidebarToggle.vue";
import BTeamSwitcher from "./BTeamSwitcher.vue";
</script>

<template>
  <header>
    <nav class="flex gap-1 p-2 items-center border-b bg-white">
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
    </nav>
  </header>
</template>
