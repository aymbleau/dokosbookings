<template>
  <header class="flex flex-wrap justify-between gap-2 items-center relative">
    <div aria-hidden="true" class="absolute w-0 top-0 bottom-0 flex justify-end items-center pointer-events-none">
      <div class="h-8 w-4 mr-4 bg-[var(--theme-primary)] rounded-full absolute"></div>
    </div>
    <slot></slot>
  </header>
</template>
