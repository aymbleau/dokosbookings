<template>
  <h2 class="text-title-2 font-bold pb-2">
    <slot />
  </h2>
</template>

<style>
.text-title-2 {
  @apply text-[18px] md:text-[21px] xl:text-[26px];
}
</style>
