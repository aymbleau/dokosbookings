import { watchImmediate } from "@vueuse/core";
import { computed } from "vue";
import { useTheming } from "./useTheming";

export function withCustomTheme() {
  const theme = useTheming()
  const background_color = computed(() => theme?.value?.background_color);
  const primary_color = computed(() => theme?.value?.primary_color);
  const text_color = computed(() => theme?.value?.text_color);

  const prop = document.body.style.setProperty.bind(document.body.style)
  watchImmediate(background_color, (c) => prop("--theme-background", c))
  watchImmediate(primary_color, (c) => prop("--theme-primary", c))
  watchImmediate(primary_color, (c) => prop("--theme-primary-light", _mix(c, "#ffffff", 0.5)))
  watchImmediate(primary_color, (c) => prop("--theme-primary-dark", _mix(c, "#000000", 0.5)))
  watchImmediate(text_color, (c) => prop("--theme-foreground", c))

  // watchImmediate(() => theme.value?.google_font, (fontName) => {
  //   if (fontName) {
  //     fontName = "Itim"
  //     document.body.style.fontFamily = fontName;

  //     const fontHref = `https://fonts.googleapis.com/css2?family=${fontName.replace(' ', '+')}&display=swap`
  //     const stylesheet = document.createElement('link');
  //     stylesheet.rel = "stylesheet";
  //     stylesheet.href = fontHref;
  //     document.head.appendChild(stylesheet);
  //   }
  // })
}

function _mix(hex1, hex2, ratio) {
  return `color-mix(in srgb, ${hex1} ${ratio * 100}%, ${hex2})`
}
