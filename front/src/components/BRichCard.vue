<script setup lang="ts">
withDefaults(
  defineProps<{
    title: string;
    image?: string;
    to?: any;
    href?: string;
    static?: boolean;
  }>(),
  {
    image: "",
  },
);
const emits = defineEmits<{
  activate: [];
}>();

function activate() {
  emits("activate");
}
</script>

<template>
  <div class="BRichCard relative select-none" :class="static && 'BRichCard--static'">
    <div class="BRichCard__top">
      <img
        v-if="image"
        class="BRichCard__image aspect-[3] md:aspect-[2]"
        :src="image"
        alt=""
      />
      <div
        v-else
        class="BRichCard__image aspect-[3] md:aspect-[2] bg-[var(--theme-primary-light)]"
      />

      <div class="BRichCard__chip-wrapper flex gap-2 p-2 max-w-full">
        <slot name="chips">
          <!-- <BRichCardChip /> -->
        </slot>
      </div>

      <div class="BRichCard__badge-wrapper flex gap-2 p-2 max-w-full">
        <slot name="badges">
          <!-- <BRichCardBadge /> -->
        </slot>
      </div>
    </div>

    <div class="BRichCard__title">
      <slot name="title">
        {{ title }}
      </slot>
    </div>

    <div
      v-if="!static"
      class="absolute inset-0 bg-red-200 rounded-[inherit] overflow-hidden opacity-0 grid"
    >
      <BButton @click="activate" :to="to" :href="href">
        {{ title }}
      </BButton>
    </div>

    <div class="BRichCard__subtitle" v-if="$slots.subtitle">
      <slot name="subtitle"></slot>
    </div>

    <slot></slot>
  </div>
</template>

<style>
.BRichCard {
  @apply rounded transition shadow-lg;
}
.BRichCard:not(.BRichCard--static) {
  @apply will-change-transform translate-y-0 hover:shadow-2xl hover:-translate-y-1;
}

.BRichCard__image {
  @apply rounded-t;
  width: 100% !important;
  height: 100% !important;
  object-fit: cover;
  grid-area: x;
}

.BRichCard__top {
  display: grid;
  grid-template-columns: 1fr;
  grid-template-rows: 1fr;
  grid-template-areas: "x";
  place-items: center;
  min-height: 42px;
}

.BRichCard__chip-wrapper {
  grid-area: x;
  place-self: end;
  position: absolute;
}

.BRichCard__badge-wrapper {
  grid-area: x;
  place-self: start;
  position: absolute;
}

.BRichCard__chip {
  @apply rounded-full p-1 shadow-lg border bg-gray-200 text-base text-black truncate;
}

.BRichCard__badge {
  @apply rounded-sm bg-gray-900 font-semibold text-base text-white px-2 py-0.5 truncate;
}

.BRichCard__title {
  @apply text-gray-900 text-xl font-bold p-2;
}

.BRichCard__subtitle {
  @apply text-gray-700 text-base font-semibold p-2 pt-0;
}
</style>
