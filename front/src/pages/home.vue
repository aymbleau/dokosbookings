<template>
  <BLayout>
    <BLayoutPage>
      <BHeader1>
        <span>Accueil</span>
      </BHeader1>

      <BButton
        :to="{ name: 'Categories' }"
        theme="blue"
        size="xl"
        leadingIcon="calendar"
      >
        Réserver des salles / machines
      </BButton>
      <BButton
        :to="{ name: 'Categories' }"
        theme="blue"
        size="xl"
        leadingIcon="calendar"
      >
        Gérer mes contrats
      </BButton>
    </BLayoutPage>
  </BLayout>
</template>
