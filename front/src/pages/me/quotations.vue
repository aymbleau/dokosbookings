<script setup lang="ts">
import BHeader from "@/components/BHeader.vue";
import BLayout from "@/components/BLayout.vue";
import BLayoutPage from "@/components/BLayoutPage.vue";
import BListOfSalesQuotation from "@/components/list/BListOfSalesQuotation.vue";
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader title="Mes commandes" />
      <main>
        <BListOfSalesQuotation />
      </main>
    </BLayoutPage>
  </BLayout>
</template>
