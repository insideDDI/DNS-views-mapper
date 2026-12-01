#!/bin/bash
for directory in  `ls | grep _dns`
    do
      cd $directory
      file="etc/named.conf"
      outfile="etc/named-normalized.conf"
      flatfile="named_flat.conf"

      echo "Processing $directory $file"
      echo "output: $outfile"
      iconv -s -t UTF-8 $file \
        | sed 's/\t/    /g'\
        | grep -v 'dnssec-enable' \
        | grep -v 'range' \
        | grep -v 'rndc' > $outfile
      # echo $( pwd )
      # echo $( ls )
      # normalize encoding
      # iconv -s -t UTF-8 $file \
      #     | sed 's/\t/    /g'\
      #     | sed 's/\/etc/etc/g'  \
#          | sed 's/\/var/var/g' \
#          | grep -v 'dnssec-enable' \
#          | grep -v 'GeoIP.acl' \
#          | grep -v 'rndc' > $outfile
      # sed 's/\/var/var/' $outfile

      named-checkconf -xpit . $outfile \
        | sed 's/\t/    /g' > $flatfile
      # named-checkconf -p $outfile > $flatfile
      mv "$flatfile" "../results/$directory-$flatfile"
      cd ..

done
