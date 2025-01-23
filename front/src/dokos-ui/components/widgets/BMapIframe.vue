<script setup lang="ts">
import { computed } from "vue";

const props = defineProps<{
  lon: number;
  lat: number;
}>();

const iframeMapUrl = computed(() => {
  const lat = props.lat;
  const lon = props.lon;

  const bboxW = 0.002;
  const bboxH = 0.001;
  const bbox = [
    lon - bboxW / 2,
    lat - bboxH / 2,
    lon + bboxW / 2,
    lat + bboxH / 2,
  ];

  const url = new URL(
    "https://www.openstreetmap.org/export/embed.html?layer=mapnik",
  );
  url.searchParams.set("bbox", bbox.join(","));
  url.searchParams.set("marker", [lat, lon].join(","));
  return url.href;
});
</script>

<template>
  <iframe class="h-auto w-full shadow-sm rounded" :src="iframeMapUrl"></iframe>
</template>
