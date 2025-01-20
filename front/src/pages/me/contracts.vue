<script setup lang="ts">
import { BHeader, BLayout, BLayoutPage } from "@/dokos-ui";
import BListOfContracts from "@/components/list/BListOfContracts.vue";
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader title="Mes contrats" />
      <main>
        <BListOfContracts />
      </main>
    </BLayoutPage>
  </BLayout>
</template>
