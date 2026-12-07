int fatorial(int n) {
    int r;
    if (n <= 1) {
        return 1;
    }
    r = fatorial(n - 1);
    return n * r;
}

int fib(int n) {
    int a, b;
    if (n < 2) {
        return n;
    }
    a = fib(n - 1);
    b = fib(n - 2);
    return a + b;
}

int main() {
    int r;
    r = fatorial(5);
    printf("%d\n", r);
    r = fib(7);
    printf("%d\n", r);
    return 0;
}
