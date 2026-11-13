<script setup lang="ts">
import { computed } from "vue";
import { createResource } from "frappe-ui";
import { Resource } from "@/types";

// const saved = defineModel<boolean>("saved");
const props = defineProps<{ res: Resource, noTitle?: boolean }>();

const likeAPI = createResource({
  url: "frappe.desk.like.toggle_like",
});

const userLikesDoc = computed(() => {
  return props.res.data.liked_by_me
});

async function like() {
  const res = await likeAPI.fetch({
    doctype: props.res.data.doctype,
    name: props.res.data.id,
    add: userLikesDoc.value ? "No" : "Yes",
  });
  props.res.reload()
}

</script>

<template>
  <BButton
    @click="like"
    variant="soft"
    :leading-icon="userLikesDoc ? 'heart#fill' : 'heart'"
    theme="pink"
  >
    <span :class="noTitle && 'sr-only'">
      <template v-if="userLikesDoc">{{ __("Saved") }}</template>
      <template v-else>
        <slot> {{ __("Save") }} </slot>
      </template>
    </span>
  </BButton>
</template>
