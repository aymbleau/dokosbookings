<script setup lang="ts">
import BButton from "@/components/BButton.vue";
import BHeader from "@/components/BHeader.vue";
import BHeader1 from "@/components/BHeader1.vue";
import BHeaderActions from "@/components/BHeaderActions.vue";
import BLayout from "@/components/BLayout.vue";
import BLayoutPage from "@/components/BLayoutPage.vue";
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader>
        <BHeader1> Titre </BHeader1>
        <BHeaderActions>
          <BButton>Action</BButton>
          <BButton>Action</BButton>
        </BHeaderActions>
      </BHeader>
      <main>
        <p>Lorem ipsum dolor sit amet consectetur adipisicing elit.</p>
      </main>
    </BLayoutPage>
  </BLayout>
</template>
