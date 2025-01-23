<script setup lang="ts">
import { BHeader, BLayout, BLayoutPage } from "@/dokos-ui";
import BListOfSalesInvoice from "@/components/list/BListOfSalesInvoice.vue";
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader title="Mes factures" />
      <main>
        <BListOfSalesInvoice />
      </main>
    </BLayoutPage>
  </BLayout>
</template>
