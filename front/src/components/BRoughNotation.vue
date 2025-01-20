<script setup lang="ts">
import { annotate } from "rough-notation";
import { nextTick, onMounted, ref, toRef, watch } from "vue";

const el = ref<HTMLDivElement>();
const annotation = ref<ReturnType<typeof annotate>>();

type PropKeys =
  | "type"
  | "animate"
  | "animationDuration"
  | "color"
  | "strokeWidth"
  | "padding"
  | "multiline"
  | "iterations";

const props = withDefaults(defineProps<Props>(), {
  show: true,
  type: "highlight",
  animate: false,
  animationDuration: 300,
  color: "hsla(60,100%,50%,0.5)",
  strokeWidth: 2,
  padding: 0,
  multiline: false,
  iterations: 1,
});

const toggle = () => {
  if (props.show) {
    annotation.value?.show();
  } else {
    annotation.value?.hide();
  }
};

onMounted(() => {
  const config = {...props}
  delete config.show

  annotation.value = annotate(el.value, config);
  nextTick(toggle);
});

watch(toRef(props, "show"), () => toggle(), { immediate: true });
watch(toRef(props, "color"), (value) => {
  annotation.value.color = value;
});
watch(toRef(props, "strokeWidth"), (value) => {
  annotation.value.strokeWidth = value;
});
watch(toRef(props, "padding"), (value) => {
  annotation.value.padding = value;
});

// import { RoughAnnotationConfig } from "rough-notation/lib/model";
type Props = { show?: boolean } & Partial<
  Pick<RoughAnnotationConfig, PropKeys>
>;
interface RoughAnnotationConfig {
  type:
    | "underline"
    | "box"
    | "circle"
    | "highlight"
    | "strike-through"
    | "crossed-off"
    | "bracket";
  multiline?: boolean;
  rtl?: boolean;
  animate?: boolean;
  animationDuration?: number;
  color?: string;
  strokeWidth?: number;
  padding?: number | [number, number] | [number, number, number, number];
  iterations?: number;
  brackets?: ("left" | "right" | "top" | "bottom")[];
}
</script>

<template>
  <span ref="el">
    <slot />
  </span>
</template>
