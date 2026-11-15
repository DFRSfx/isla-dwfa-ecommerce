<template>
  <div class="sk" aria-hidden="true">
    <div class="skeleton sk__media" />
    <div class="sk__row">
      <div class="skeleton sk__line" style="width: 58%" />
      <div class="skeleton sk__line" style="width: 16%" />
    </div>
    <div class="skeleton sk__bar" style="width: 34%" />
  </div>
</template>

<style scoped>
/* Mesma geometria do ProductCard: o catálogo não salta quando os dados chegam. */
.sk {
  display: flex;
  flex-direction: column;
}
.sk__media {
  aspect-ratio: 4 / 5;
}
.sk__row {
  display: flex;
  justify-content: space-between;
  padding-top: var(--s-3);
}
.sk__line {
  height: 16px;
  margin: 3px 0;
}
.sk__bar {
  height: 12px;
  margin: 5px 0 3px;
}
</style>
