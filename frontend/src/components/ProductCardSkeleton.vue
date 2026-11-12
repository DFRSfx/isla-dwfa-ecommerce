<template>
  <div class="sk" aria-hidden="true">
    <div class="skeleton sk__media" />
    <div class="sk__row">
      <div class="skeleton sk__bar" style="width: 40%" />
      <div class="skeleton sk__bar" style="width: 20%" />
    </div>
    <div class="skeleton sk__line" style="width: 75%" />
    <div class="skeleton sk__line" style="width: 25%" />
  </div>
</template>

<style scoped>
.sk {
  display: flex;
  flex-direction: column;
  gap: var(--s-1);
}
.sk__media {
  aspect-ratio: 4 / 5;
  border-radius: var(--r-md);
  margin-bottom: var(--s-2);
}
.sk__row {
  display: flex;
  justify-content: space-between;
  padding-top: var(--s-1);
}
.sk__bar {
  height: 11px;
  margin: 2px 0 3px;
}
.sk__line {
  height: 15px;
  margin: 3px 0 4px;
}
</style>
