<template>
  <header class="flex flex-wrap justify-between gap-2 items-center relative">
    <slot></slot>
    <div aria-hidden="true" class="absolute w-0 h-0 flex justify-start items-center pointer-events-none text-[24px] md:text-[32px] xl:text-[42px]">
      <div class="h-[1em] w-[0.4em] left-[-0.2em] BLayoutPage__negate-padding !mt-0 bg-[var(--theme-primary)] rounded-full absolute"></div>
    </div>
  </header>
</template>
