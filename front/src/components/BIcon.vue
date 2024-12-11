<script setup lang="ts">
import { FeatherIcon } from "frappe-ui";
import { computed } from "vue";

const props = defineProps<{
  name: string;
  size: number | string;
}>();

const ATTRS = ["fill", "shade", "thick"];

const attributes = computed(() => {
  let iconName = props.name;
  const classes = [
    typeof props.size == "number" ? `size-${props.size ?? 4}` : props.size,
  ];

  for (const attr of ATTRS) {
    if (props.name?.includes(":" + attr)) {
      iconName = iconName.replaceAll(":" + attr, "");
      classes.push("BIcon--" + attr);
    }
  }

  return {
    name: iconName,
    class: classes,
  };
});
</script>

<template>
  <FeatherIcon v-bind="attributes" />
</template>

<style>
.BIcon {
  fill: transparent;
  stroke: currentColor;
}
.BIcon--fill {
  fill: currentColor;
  stroke: currentColor;
}
.BIcon--shade {
  fill: currentColor;
  fill-opacity: 0.4;
  stroke: currentColor;
}
.BIcon--thick {
  stroke-width: 3;
}
</style>
