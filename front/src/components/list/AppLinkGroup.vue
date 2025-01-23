<template>
  <div class="flex">
    <slot />
  </div>
</template>

<style scoped>
:deep(> .BButton:not(:last-child)) {
  border-top-right-radius: 0 !important;
  border-bottom-right-radius: 0 !important;
}
:deep(> .BButton:not(:first-child)) {
  border-top-left-radius: 0 !important;
  border-bottom-left-radius: 0 !important;
}
:deep(> .BButton:not(:first-child):not(:only-child)) {
  border-left: 1px solid transparent;
}
</style>
