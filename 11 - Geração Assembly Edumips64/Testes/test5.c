int dobro(int x) {
    return x * 2;
}

int soma(int a, int b) {
    return a + b;
}

int soma5(int a, int b, int c, int d, int e) {
    return a + b + c + d + e;
}

int main() {
    int r;
    r = dobro(dobro(3));
    printf("%d\n", r);
    r = soma(dobro(2), dobro(5));
    printf("%d\n", r);
    r = soma5(1, 2, soma(1, 2), dobro(2), 5);
    printf("%d\n", r);
    return 0;
}
