#!/bin/bash

tail -n +2 usuarios.csv | while IFS=, read -r uid mail resto
do

    echo "Exportando $mail"

    bash export_one_user.sh "$mail"

done
