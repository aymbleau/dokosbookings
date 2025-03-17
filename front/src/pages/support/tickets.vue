<script setup lang="ts">
import { BHeader, BLayout, BLayoutPage } from "@/dokos-ui";
import BListOfTickets from "@/components/list/BListOfTickets.vue";
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader title="Mes tickets" />
      <main>
        <BListOfTickets />
      </main>
    </BLayoutPage>
  </BLayout>
</template>