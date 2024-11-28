<script setup lang="ts">
import BCreditBalance from "@/components/BCreditBalance.vue";
import BCreditTypesGrid from "@/components/BCreditTypesGrid.vue";
import BHeader from "@/components/BHeader.vue";
import BHeader2 from "@/components/BHeader2.vue";
import BLayout from "@/components/BLayout.vue";
import BLayoutPage from "@/components/BLayoutPage.vue";
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader title="Crédits" />

      <main class="space-y-4">
        <section>
          <BHeader2>Solde de crédits</BHeader2>
          <BCreditBalance />
        </section>
        <section>
          <BHeader2>Obtenir des crédits</BHeader2>
          <BCreditTypesGrid :limit="3" />
        </section>
      </main>
    </BLayoutPage>
  </BLayout>
</template>
