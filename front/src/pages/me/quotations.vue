<script setup lang="ts">
import { BHeader, BLayout, BLayoutPage } from "@/dokos-ui";
import BListOfSalesQuotation from "@/components/list/BListOfSalesQuotation.vue";
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader :title="__('My orders')" />
      <main>
        <BListOfSalesQuotation />
      </main>
    </BLayoutPage>
  </BLayout>
</template>
