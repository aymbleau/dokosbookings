<script setup lang="ts">
import { computed } from "vue";
import { createResource } from "frappe-ui";
import { session } from "@/composables/session";
import { Resource } from "@/types";

// const saved = defineModel<boolean>("saved");
const props = defineProps<{ res: Resource, noTitle?: boolean }>();

const likeAPI = createResource({
  url: "frappe.desk.like.toggle_like",
});

console.log("props", props.res.data)

const userLikesDoc = computed(() => {
  const user = session.user
  return props.res.data.liked_by.includes(user)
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
      <template v-if="userLikesDoc">Enregistré</template>
      <template v-else>
        <slot> Enregistrer </slot>
      </template>
    </span>
  </BButton>
</template>
