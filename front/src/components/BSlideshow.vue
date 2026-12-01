<script setup lang="ts">
import { ref, computed } from "vue";

const props = defineProps<{
  images: { image: string; heading?: string }[];
  fallbackImage?: string;
  class?: string;
}>();

const current = ref(0);
const dragging = ref(false);
const dragOffset = ref(0);

const slides = computed(() => {
  if (props.images?.length) return props.images;
  if (props.fallbackImage) return [{ image: props.fallbackImage }];
  return [];
});

const hasMultiple = computed(() => slides.value.length > 1);

function go(delta: number) {
  current.value = (current.value + delta + slides.value.length) % slides.value.length;
}

// Pointer drag for touch and mouse swipe
let startX = 0;
let startY = 0;
let locked = false;

function onPointerDown(e: PointerEvent) {
  if (!hasMultiple.value) return;
  if ((e.target as HTMLElement).closest("button")) return;
  startX = e.clientX;
  startY = e.clientY;
  locked = false;
  dragging.value = true;
  dragOffset.value = 0;
  (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
}

function onPointerMove(e: PointerEvent) {
  if (!dragging.value) return;
  const dx = e.clientX - startX;
  const dy = e.clientY - startY;

  if (!locked) {
    if (Math.abs(dx) < 5 && Math.abs(dy) < 5) return;
    if (Math.abs(dy) > Math.abs(dx)) {
      dragging.value = false;
      dragOffset.value = 0;
      return;
    }
    locked = true;
  }

  e.preventDefault();
  dragOffset.value = dx;
}

function onPointerUp() {
  if (!dragging.value) return;
  dragging.value = false;

  const threshold = 50;
  if (dragOffset.value > threshold) {
    go(-1);
  } else if (dragOffset.value < -threshold) {
    go(1);
  }
  dragOffset.value = 0;
}
</script>

<template>
  <div
    v-if="slides.length"
    class="relative group overflow-hidden"
    :class="props.class"
    tabindex="0"
    role="region"
    :aria-label="__('Slideshow')"
    @keydown.left="hasMultiple && go(-1)"
    @keydown.right="hasMultiple && go(1)"
    @pointerdown="onPointerDown"
    @pointermove="onPointerMove"
    @pointerup="onPointerUp"
    @pointercancel="onPointerUp"
  >
    <div
      class="flex h-full max-h-[inherit] touch-pan-y"
      :class="dragging ? '' : 'transition-transform duration-300 ease-out'"
      :style="{ transform: `translateX(calc(-${current * 100}% + ${dragOffset}px))` }"
    >
      <img
        v-for="(slide, i) in slides"
        :key="i"
        :src="slide.image"
        :alt="slide.heading || ''"
        class="w-full max-h-[inherit] shrink-0 object-cover select-none"
        draggable="false"
      />
    </div>

    <!-- Navigation arrows -->
    <template v-if="hasMultiple">
      <button
        class="absolute left-2 top-1/2 -translate-y-1/2 bg-black/40 hover:bg-black/60 text-white rounded-full size-8 grid place-items-center opacity-0 group-hover:opacity-100 transition-opacity"
        @click.stop="go(-1)"
        :aria-label="__('Previous')"
      >
        <svg class="size-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="15 18 9 12 15 6"/></svg>
      </button>
      <button
        class="absolute right-2 top-1/2 -translate-y-1/2 bg-black/40 hover:bg-black/60 text-white rounded-full size-8 grid place-items-center opacity-0 group-hover:opacity-100 transition-opacity"
        @click.stop="go(1)"
        :aria-label="__('Next')"
      >
        <svg class="size-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"/></svg>
      </button>

      <!-- Dots -->
      <div class="absolute bottom-2 left-1/2 -translate-x-1/2 flex gap-1.5">
        <button
          v-for="(_, i) in slides"
          :key="i"
          class="size-2 rounded-full transition-colors"
          :class="i === current ? 'bg-white' : 'bg-white/50 hover:bg-white/75'"
          @click.stop="current = i"
          :aria-label="__('Slide {0}', [i + 1])"
        />
      </div>
    </template>
  </div>
</template>
