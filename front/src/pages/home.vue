<script setup lang="ts">
import BButtonCard from "@/components/BButtonCard.vue";
import BHeader from "@/components/BHeader.vue";
import BHeader2 from "@/components/BHeader2.vue";
import BLayoutBasicGrid from "@/components/BLayoutBasicGrid.vue";
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader title="Accueil" />

      <section>
        <BHeader2>
          Liens rapides
        </BHeader2>
        <BLayoutBasicGrid>
          <BButtonCard
            :to="{ name: 'Categories' }"
            theme="white"
            icon="clock:shade.text-primary"
            title="Réservations"
          >
            Réserver des salles, du matériel
          </BButtonCard>
          <BButtonCard
            :to="{ name: 'Events' }"
            theme="white"
            icon="calendar:shade.text-primary"
            title="Évènements"
          >
            Participez à des évènements
          </BButtonCard>
          <BButtonCard
            :to="{ name: 'Contracts' }"
            theme="white"
            icon="pen-tool:shade.text-primary"
            title="Contrats"
          >
            Gérez vos contrats
          </BButtonCard>
        </BLayoutBasicGrid>
      </section>
    </BLayoutPage>
  </BLayout>
</template>
