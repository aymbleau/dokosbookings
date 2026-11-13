<script setup>
import BCartButton from "@/components/BCartButton.vue";
import BCartDrawer from "@/components/cart/BCartDrawer.vue";
import BLayoutBrand from "@/components/BLayoutBrand.vue";
import BTeamSwitcher from "@/components/BTeamSwitcher.vue";
import { Dropdown as FDropdown, Button, FeatherIcon } from "frappe-ui";
import { isGuest, session } from "@/composables/session";
import { useCartRailVisible } from "@/composables/useCart";
import BButton from "@/dokos-ui/components/buttons/BButton.vue";
import BSidebarToggle from "@/dokos-ui/components/buttons/BSidebarToggle.vue";
import { useMulticompany } from "@/composables/settings";

const multicompany = useMulticompany();

const railVisible = useCartRailVisible();
</script>

<template>
  <BSidebarToggle />
  <a href="/" class="truncate mr-auto">
    <BLayoutBrand />
  </a>

  <BButton
    v-if="multicompany.enabled"
    class="shrink min-w-0"
    variant="ghost"
    leading-icon="map-pin"
    :to="{ name: 'Venue', query: { redirect: $route.fullPath } }"
    :aria-label="multicompany.current_venue ? __('Venue: {0}. Change venue', [multicompany.current_venue.label]) : __('Choose a venue')"
  >
    <span class="truncate">{{ multicompany.current_venue?.label || __("Choose a venue") }}</span>
  </BButton>

  <BButton v-if="isGuest()" theme="primary" :to="{ name: 'Login' }">
    {{ __("Log in") }}
  </BButton>
  <template v-else>
    <BTeamSwitcher class="shrink-0" />
    <BCartButton class="shrink-0" />
    <BCartDrawer v-if="!railVisible" />
    <FDropdown
      :options="[
        {
            label: __('My Account'),
            onClick: () => $router.push({ name: 'Account' }),
        },
        {
            label: __('Log out'),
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
