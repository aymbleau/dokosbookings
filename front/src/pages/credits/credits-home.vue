<script setup lang="ts">
import BCreditTypesGrid from "@/components/BCreditTypesGrid.vue";
import BHeader from "@/components/BHeader.vue";
import BHeader1 from "@/components/BHeader1.vue";
import BHeader2 from "@/components/BHeader2.vue";
import BLayout from "@/components/BLayout.vue";
import BLayoutPage from "@/components/BLayoutPage.vue";
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader>
        <BHeader1>
          <span>Crédits</span>
        </BHeader1>
      </BHeader>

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
