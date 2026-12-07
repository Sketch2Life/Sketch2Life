# FEAT-108 decisions

- The VNPAY return stays an HTTPS URL on the API host because VNPAY redirects with HTTP(S) only; the bridge hands over to the app by its custom scheme.
