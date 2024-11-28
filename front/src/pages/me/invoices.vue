<script setup lang="ts">
import BHeader from "@/components/BHeader.vue";
import BLayout from "@/components/BLayout.vue";
import BLayoutPage from "@/components/BLayoutPage.vue";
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
