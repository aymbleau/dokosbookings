<script setup lang="ts">
import { BHeader, BLayout, BLayoutPage } from "@/dokos-ui";
import BListOfSalesOrder from "@/components/list/BListOfSalesOrder.vue";
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader title="Mes commandes" />
      <main>
        <BListOfSalesOrder />
      </main>
    </BLayoutPage>
  </BLayout>
</template>
