<script setup lang="ts">
import BHeader from "@/components/BHeader.vue";
import BLayout from "@/components/BLayout.vue";
import BLayoutPage from "@/components/BLayoutPage.vue";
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
