<script setup>
import BCartButton from "@/components/BCartButton.vue";
import BLayoutBrand from "@/components/BLayoutBrand.vue";
import BTeamSwitcher from "@/components/BTeamSwitcher.vue";
import { Dropdown as FDropdown, Button, FeatherIcon } from "frappe-ui";
import { isGuest, session } from "@/composables/session";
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
    <FDropdown
      :options="[
        {
            label: 'Mon Compte',
            onClick: () => $router.push({ name: 'Account' }),
        },
        {
            label: 'Se Déconnecter',
            onClick: () => session.logout.submit(),
        },
      ]"
      size="sm"
    >
    <Button>
      <template #icon>
        <FeatherIcon
          name="user"
          class="h-4 w-4"
        />
      </template>
    </Button>
  </FDropdown>
  </template>
</template>
