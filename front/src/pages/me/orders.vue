<script setup lang="ts">
import { BHeader, BLayout, BLayoutPage } from "@/dokos-ui";
import BListOfSalesOrder from "@/components/list/BListOfSalesOrder.vue";
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader :title="__('My orders')" />
      <main>
        <BListOfSalesOrder />
      </main>
    </BLayoutPage>
  </BLayout>
</template>
