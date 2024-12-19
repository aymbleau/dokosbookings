<script setup>
import BSidebarToggle from "./BSidebarToggle.vue";
</script>

<template>
  <header>
    <nav class="flex gap-1 p-2 items-center border-b bg-white">
      <BSidebarToggle />
      <a href="/" class="truncate mr-auto">
        <BLayoutBrand />
      </a>
      <BTeamSwitcher class="shrink-0" />
      <BCartButton class="shrink-0" />
      <FButton class="shrink-0" icon="bell" />
      <FButton class="shrink-0" icon="user" />
    </nav>
  </header>
</template>
