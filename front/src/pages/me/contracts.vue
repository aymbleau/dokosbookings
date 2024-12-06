<script setup lang="ts">
import BHeader from "@/components/BHeader.vue";
import BLayout from "@/components/BLayout.vue";
import BLayoutPage from "@/components/BLayoutPage.vue";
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
