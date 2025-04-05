<script setup lang="ts">
import { BHeader, BLayout, BLayoutPage, BButton } from "@/dokos-ui";
import BListOfTickets from "@/components/list/BListOfTickets.vue";
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader title="Mes tickets">
        <div>
          <BButton
            to="/ticket/new"
            theme="black"
            variant="solid"
            >+ Nouveau ticket</BButton>
        </div>
      </BHeader>
      <main>
        <BListOfTickets />
      </main>
    </BLayoutPage>
  </BLayout>
</template>