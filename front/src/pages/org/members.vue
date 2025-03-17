<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { createResource, Dialog as FDialog } from "frappe-ui";
import {
  BAlert,
  BBadge,
  BHeader,
  BHeader2,
  BButtonCard,
  BInput,
  BLayoutGrid,
} from "@/dokos-ui";
import {
  useSelectedCustomer,
  useSelectedCustomerInfo,
} from "@/composables/useCustomer";
import { watchImmediate } from "@vueuse/core";
import ResLoading from "@/components/list/ResLoading.vue";
import { session } from "@/composables/session";
import { usePermissions } from "@/composables/usePermissions";

const permMapping = createResource({
  url: "bookings.ui.api.list_permission_specs",
  auto: true,
});

const orgMembers = createResource({ url: "bookings.ui.api.list_org_members" });
watchImmediate(useSelectedCustomer(), () => orgMembers.fetch());

const myPermissions = usePermissions();

const setter = createResource({
  url: "bookings.ui.api.upsert_org_members",
  onSuccess() {
    orgMembers.reload();
    myPermissions.reload();
    // TODO: refresh available customer list
  },
});

const draftMembers = ref([] as member_t[]);

watch(
  () => orgMembers.data,
  (members) => {
    // Reset the draft members
    draftMembers.value = members?.map((m) => ({ ...m })) ?? [];
  },
  { immediate: true },
);

function save() {
  if (updates.value) {
    setter.fetch({ updates: updates.value });
  } else {
    discard();
  }
}

function discard() {
  orgMembers.fetch();
}

const updates = computed(() => {
  if (!permMapping.data) return null;
  if (!orgMembers.data) return null;

  let anyDirty = false;
  const dirtyFields = {};

  for (const member of draftMembers.value) {
    const originalMember = orgMembers.data?.find((m) => m.user === member.user);
    const keys = permMapping.data
      .map((x) => x.fieldname)
      .concat(["ADDED", "REMOVED"]);
    for (const key of keys) {
      let originalValue = originalMember?.[key];
      if (key === "REMOVED" && !originalValue && !member[key]) {
        originalValue = member[key];
      }
      if (member[key] !== originalValue) {
        dirtyFields[member.user] ??= {};
        dirtyFields[member.user][key] = !!member[key];
        anyDirty = true;
      }
    }
  }
  return anyDirty ? dirtyFields : null;
});

function hasChanged(user: string, key: string) {
  if (updates.value && user in updates.value && key in updates.value[user]) {
    return true;
  }
  return false;
}

function isPermCheckboxDisabled(user: string, key: string) {
  return (
    user === session.user && (key == "REMOVED" || key == "p_manage_members")
  );
}

function isPermCheckboxHidden(user: string, key: string) {
  return getDraftMember(user)?.REMOVED == true && key !== "REMOVED";
}

function getDraftMember(user: string) {
  return draftMembers.value?.find((x) => x.user === user);
}

function getRole(member) {
  if (member.ADDED) {
    return "Nouveau";
  } else if (member.REMOVED) {
    return "Supprimé";
  } else if (member.p_manage_members) {
    return "Administrateur";
  } else if (member.p_read_all_invoices) {
    return "Comptable";
  }
  return "Membre";
}

function makeMember(data) {
  for (const s of permMapping.data) {
    const key = s.fieldname;
    data[key] = !!data[key]; // Cast to boolean because the checkbox doesn't support ints
  }
  return data;
}

const addNewMemberDialog = ref(false);
const newMemberUserEmail = ref("");
function addMember() {
  if (!newMemberUserEmail.value) return;
  draftMembers.value.push(
    makeMember({ user: newMemberUserEmail.value, ADDED: true }),
  );
  addNewMemberDialog.value = false;
  newMemberUserEmail.value = "";
}
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader title="Gérer les membres" />

      <BAlert v-if="orgMembers.error?.messages">
        {{ orgMembers.error?.messages?.join(" ") }}
      </BAlert>

      <form v-else @submit.prevent="" class="flex flex-col">
        <BHeader2>
          {{ useSelectedCustomerInfo().value?.customer_name }}
        </BHeader2>

        <ResLoading
          :resource="setter"
          no-refresh
          no-loading
          title="An error occurred while saving permissions."
        />

        <div class="pb-2">
          <span v-if="!updates">
            Cliquez sur les cases à cocher pour modifier les permissions.
          </span>

          <span role="status" aria-live="polite" class="text-primary-dark">
            <span v-if="updates">
              Il y a des modifications non enregistrées.
              <button class="underline" @click="save()">
                Enregistrer les modifications</button
              >.
            </span>
          </span>
        </div>

        <BLayoutGrid class="mb-4" child-size="300px">
          <fieldset
            v-for="member in draftMembers"
            class="shadow-sm border rounded flex flex-col gap-2 p-2"
            :class="[
              member.REMOVED && 'bg-red-100',
              member.ADDED && 'bg-green-50',
            ]"
            :key="member.user"
          >
            <legend
              class="text-xl font-medium text-gray-800 flex items-center flex-wrap gap-1"
              style="float: left"
            >
              <span>
                {{ member.user }}
              </span>

              <BBadge variant="soft" theme="gray">
                {{ getRole(member) }}
              </BBadge>
            </legend>

            <div class="flex flex-col gap-1">
              <template v-for="mapping in permMapping.data">
                <label
                  class="flex items-center gap-2 relative"
                  v-if="!isPermCheckboxHidden(member.user, mapping.fieldname)"
                >
                  <span class="text-primary flex">
                    <input
                      :disabled="
                        isPermCheckboxDisabled(member.user, mapping.fieldname)
                      "
                      class="rounded-sm !text-[inherit]"
                      type="checkbox"
                      v-model="member[mapping.fieldname]"
                    />
                  </span>
                  <span>{{ mapping.label }}</span>
                  <span
                    v-if="hasChanged(member.user, mapping.fieldname)"
                    aria-label="Modified but not yet saved"
                    title="Modified but not yet saved"
                    class="absolute flex items-center top-[-1px] bottom-[-1px] w-full"
                    style="z-index: -1"
                  >
                    <span class="rounded-sm h-full w-full bg-blue-500"></span>
                  </span>
                </label>
              </template>
            </div>

            <label
              v-if="
                !isPermCheckboxHidden(member.user, 'REMOVED') &&
                !isPermCheckboxDisabled(member.user, 'REMOVED')
              "
              class="text-gray-800 mt-auto self-start AppLinkWrapper"
            >
              <input class="sr-only" type="checkbox" v-model="member.REMOVED" />
              <span class="sr-only">
                Supprimez ce membre en cochant cette case.
              </span>
              <BButton
                aria-hidden="true"
                as="div"
                v-if="!member.REMOVED"
                theme="red"
                variant="soft"
                icon-right="user-minus"
              >
                Supprimer
              </BButton>
              <BButton
                aria-hidden="true"
                as="div"
                v-else-if="getDraftMember(member.user)?.REMOVED != null"
                icon-right="rotate-ccw"
              >
                Rétablir le membre
              </BButton>
            </label>
          </fieldset>

          <BButtonCard
            variant="soft"
            theme="green"
            icon="plus"
            @click="addNewMemberDialog = true"
            title="Ajouter un membre"
          />
        </BLayoutGrid>

        <FDialog
          v-model="addNewMemberDialog"
          :options="{ title: 'Ajouter un membre' }"
        >
          <template #body-content>
            <form @submit.prevent="addMember()" class="space-y-2">
              <p class="text-gray-800 mb-4">
                Saisissez l'adresse électronique du nouveau membre. Vous devrez
                enregistrer les autorisations pour que le nouveau membre soit
                ajouté. Veuillez noter que l'utilisateur recevra un courriel
                pour créer son compte s'il n'en a pas déjà un.
              </p>
              <BInput
                required
                label="Adresse e-mail"
                v-model="newMemberUserEmail"
              />
              <BButton type="submit" theme="green" trailing-icon="check">
                Valider
              </BButton>
            </form>
          </template>
        </FDialog>

        <div class="flex items-center gap-2">
          <BButton
            :disabled="!updates || setter.loading"
            :theme="updates ? 'primary' : 'gray'"
            size="lg"
            variant="soft"
            @click="discard()"
          >
            Annuler
          </BButton>
          <BButton
            :disabled="!updates"
            :loading="setter.loading"
            :theme="updates ? 'primary' : 'gray'"
            size="lg"
            variant="solid"
            trailing-icon="check"
            @click="save()"
          >
            Enregistrer les modifications
          </BButton>
        </div>
      </form>
    </BLayoutPage>
  </BLayout>
</template>

<style>
input[type="checkbox"]:disabled {
  filter: grayscale();
}
label:has(input[type="checkbox"]:disabled) {
  opacity: 0.7;
}
</style>
