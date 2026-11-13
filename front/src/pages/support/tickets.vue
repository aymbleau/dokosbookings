<script setup lang="ts">
import { BHeader, BLayout, BLayoutPage, BButton } from "@/dokos-ui";
import BListOfTickets from "@/components/list/BListOfTickets.vue";
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader :title="__('My tickets')">
        <div>
          <BButton
            to="/ticket/new"
            theme="black"
            variant="solid"
            >{{ __("+ New ticket") }}</BButton>
        </div>
      </BHeader>
      <main>
        <BListOfTickets />
      </main>
    </BLayoutPage>
  </BLayout>
</template>