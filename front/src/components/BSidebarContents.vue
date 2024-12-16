<script setup lang="ts">
import { useWebsiteSettings } from "@/composables/useTheming";

const ws = useWebsiteSettings();
</script>

<template>
  <BSidebarLink to="/" icon="home" label="Accueil" />
  <BSidebarLink to="/categories" icon="clock" label="Réservations" />
  <BSidebarLink to="/events" icon="calendar" label="Évènements" />
  <BSidebarLink to="/credits" icon="plus-circle" label="Crédits" />

  <hr>

  <BSidebarLink href="/forum" icon="message-circle" label="Forum" />
  <BSidebarLink href="/blog" icon="bell" label="Actualités" />
  <BSidebarLink href="/trombinoscope" icon="users" label="Trombinoscope" />
  <BSidebarLink href="/kb" icon="help-circle" label="Articles d'aide" />
  <BSidebarLink href="/issues" icon="alert-octagon" label="Tickets" />

  <hr>
  <BSidebarLink to="/account" icon="user" label="Mon compte" />
  <BSidebarLink to="/orders" icon="package" label="Commandes" />
  <BSidebarLink to="/invoices" icon="file-text" label="Factures" />
  <BSidebarLink to="/contracts" icon="pen-tool" label="Contrats" />

  <hr>
  <BSidebarLink href="/" target="" icon="globe" label="Retourner au site web" />

  <div class="flex-1 grow" />
  <hr />

  <BButton v-for="it in ws?.footer_items" size="xs" variant="text" :href="it.url">
    {{ it.label }}
  </BButton>
  <div class="text-xs" v-if="ws?.copyright">
    {{ ws?.copyright }}
  </div>
  <!-- <div class="text-2xs" v-if="ws?.address" v-html="ws?.address" /> -->
  <!-- <hr class="sticky bottom-0" /> -->
</template>
