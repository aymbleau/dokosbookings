<script setup lang="ts">
import { useCart } from "@/composables/useCart";
import { useWebsiteSettings } from "@/composables/useTheming";
import BBadge from "./BBadge.vue";
import BSidebarLink from "./BSidebarLink.vue";
import { formatCurrency } from "@/composables/format";

const ws = useWebsiteSettings();
const cart = useCart();
</script>

<template>
  <BSidebarLink :to="{ name: 'Home' }" icon="home" label="Accueil" />
  <BSidebarLink :to="{ name: 'Resources' }" icon="clock" label="Réservations" />
  <BSidebarLink :to="{ name: 'Events' }" icon="calendar" label="Évènements" />
  <BSidebarLink
    :to="{ name: 'CreditsHome' }"
    icon="plus-circle"
    label="Crédits"
  />

  <hr />

  <BSidebarLink href="/forum" icon="message-circle" label="Forum" />
  <BSidebarLink :to="{ name: 'Blog Posts' }" icon="bell" label="Actualités" />
  <BSidebarLink
    :to="{ name: 'Published Profiles' }"
    icon="users"
    label="Trombinoscope"
  />
  <BSidebarLink href="/kb" icon="help-circle" label="Articles d'aide" />
  <BSidebarLink href="/issues" icon="alert-octagon" label="Tickets" />

  <hr />
  <BSidebarLink to="/account" icon="user" label="Mon compte" />

  <BSidebarLink
    v-if="cart?.items?.length"
    to="/cart"
    icon="shopping-cart"
    label="Panier"
  >
    <div class="relative">
      <span> Panier </span>
      <BBadge v-if="cart?.total_qty" size="sm" theme="red" class="font-bold tabular-nums">
        {{ cart.total_qty }}
      </BBadge>
    </div>
    <span v-if="cart?.total_qty" class="flex-1 text-right text-sm truncate">
      {{ formatCurrency(cart.grand_total, cart.currency) }}
      TTC
    </span>
  </BSidebarLink>
  <BSidebarLink to="/orders" icon="package" label="Commandes" />
  <BSidebarLink to="/invoices" icon="file-text" label="Factures" />
  <BSidebarLink to="/contracts" icon="pen-tool" label="Contrats" />

  <hr />
  <BSidebarLink href="/" target="" icon="globe" label="Retourner au site web" />

  <div class="flex-1 grow" />
  <hr />

  <BButton
    v-for="it in ws?.footer_items"
    size="xs"
    variant="text"
    :href="it.url"
  >
    {{ it.label }}
  </BButton>
  <div class="text-xs" v-if="ws?.copyright">
    {{ ws?.copyright }}
  </div>
  <!-- <div class="text-2xs" v-if="ws?.address" v-html="ws?.address" /> -->
  <!-- <hr class="sticky bottom-0" /> -->
</template>
